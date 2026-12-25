import logging

from django.conf import settings
from django.db import transaction
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle, ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from . import services, tasks, tokens
from .models import EmailVerificationToken, Status, User
from .serializers import (
    LoginSerializer,
    RegisterSerializer,
    ResendVerificationSerializer,
    UserSerializer,
    UserUpdateSerializer,
    VerifyEmailSerializer,
)
from .throttles import ResendVerificationThrottle

logger = logging.getLogger(__name__)

# A helper function for queueing email send
def queue_email(task, *args) -> None:
    """Send an email in the background once the database change is saved.
        - robust=True means that if the queue is down the error is logged and the request still
          succeeds. The account is kept and the user can ask for the email again."""
    transaction.on_commit(lambda: task.delay(*args), robust=True)


# A public view class that anyone can call
class PublicView(APIView):
    """A public view that anyone can call."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

# User registration view
class RegisterView(PublicView):
    """Register a new user account.
        - Robust: if the email queue is down, the account is still created and the user can ask for the email again.
        - Rate limited: to avoid abuse, this endpoint is rate limited.
    """
    
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    # POST /register
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic(): # the account creation and the email queue succeed or fail together
            user = serializer.save()
            queue_email(tasks.send_verification_email, str(user.id))
        message = (
            "Account created. Check your email for the verification link. "
            "If it does not arrive, you can ask for it again."
        )
        return Response(
            {"message": message, "user": UserSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


# View for verifying email  
class VerifyEmailView(PublicView):
    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():  # the token and the account change succeed or fail together
                user = tokens.consume_one_time_token(
                    EmailVerificationToken, serializer.validated_data["token"]
                )
                if not user.is_email_verified:
                    user.is_email_verified = True
                    user.save(update_fields=["is_email_verified"])
        except tokens.InvalidToken:
            return Response(
                {
                    "detail": (
                        "This link is invalid, expired or already used. You can ask for a new one."
                    ),
                    "code": "invalid_token",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"message": "Your email address is verified. You can now sign in."})


# View for resending verification email
class ResendVerificationView(PublicView):
    throttle_classes = [ResendVerificationThrottle]

    def post(self, request):
        serializer = ResendVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        user = User.objects.filter(email=email).first()
        if user and user.is_active and not user.is_email_verified:
            queue_email(tasks.send_verification_email, str(user.id))
        # The same message is given
        return Response(
            {"message": "If this address has an unverified account, we have sent a new link."},
            status=status.HTTP_202_ACCEPTED,
        )


# Sign-in, sessions and the signed-in user views
def _set_refresh_cookie(response, user, refresh: str) -> None:
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        refresh,
        max_age=int(settings.REFRESH_TOKEN_LIFETIME_BY_ROLE[user.role].total_seconds()),
        path=settings.REFRESH_COOKIE_PATH,
        httponly=True, 
        secure=not settings.DEBUG,
        samesite="Strict",
    )


def _clear_refresh_cookie(response) -> None:
    response.delete_cookie(
        settings.REFRESH_COOKIE_NAME, path=settings.REFRESH_COOKIE_PATH, samesite="Strict"
    )


def _session_response(user, status_code=status.HTTP_200_OK) -> Response:
    """The access token goes in the body while the refresh token goes in the cookie only."""
    pair = tokens.issue_login_tokens(user)
    response = Response({"access": pair["access"], "user": UserSerializer(user).data}, status_code)
    _set_refresh_cookie(response, user, pair["refresh"])
    return response


def _error(detail: str, code: str, status_code: int) -> Response:
    return Response({"detail": detail, "code": code}, status=status_code)


class LoginView(PublicView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = services.sign_in_with_password(
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
                ip=BaseThrottle().get_ident(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except services.SignInError as error:
            return _error(error.message, error.code, error.status_code)
        return _session_response(user)


class RefreshView(PublicView):
    """Swaps the refresh cookie for a new access token and a new refresh cookie.
        - The old refresh token is revoked, and the new one lasts the role's session time again, so a session ends after that much inactivity.
    """

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "token"

    def post(self, request):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if not raw:
            return _error("Please sign in.", "no_session", status.HTTP_401_UNAUTHORIZED)
        try:
            old = RefreshToken(raw)  # refuses a bad, expired or revoked token
            user = User.objects.filter(pk=old["user_id"]).first()
        except TokenError:
            response = _error("Please sign in again.", "session_ended", 401)
            _clear_refresh_cookie(response)
            return response
        if user is None or not user.is_active or user.status != Status.ACTIVE:
            if user is not None:
                tokens.revoke_all_refresh_tokens(user)
            response = _error("Please sign in again.", "session_ended", 401)
            _clear_refresh_cookie(response)
            return response
        old.blacklist()
        return _session_response(user)


class LogoutView(PublicView):
    """Ends the session on the server and removes the cookie."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "token"

    def post(self, request):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if raw:
            tokens.revoke_refresh_token(raw)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        _clear_refresh_cookie(response)
        return response


class MeView(APIView):
    """The signed-in user's own account."""

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = UserUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)