import logging

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status, generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle, ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from . import google, services, tasks, tokens
from .models import (
    AdminInviteToken,
    EmailVerificationToken,
    PasswordResetToken,
    Role,
    SignInLog,
    Status,
    User,
)
from .serializers import (
    AcceptInviteSerializer,
    AccountActionResultSerializer,
    AdminUserSerializer,
    GoogleLoginSerializer,
    InviteAdminSerializer,
    LoginSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    ResendVerificationSerializer,
    UserListQuerySerializer,
    UserSerializer,
    UserStatusSerializer,
    UserUpdateSerializer,
    VerifyEmailSerializer,
)
from .throttles import (
    AdminActionThrottle,
    PasswordResetAccountThrottle, 
    ResendVerificationThrottle
)
from .pagination import UserPagination
from .permissions import IsAdminRole, IsSuperAdmin, record_denied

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


def _clear_nonce_cookie(response) -> None:
    response.delete_cookie(
        settings.GOOGLE_NONCE_COOKIE_NAME, path=settings.GOOGLE_NONCE_COOKIE_PATH, samesite="Strict"
    )


class GoogleNonceView(PublicView):
    """Gives the frontend a single-use nonce to pass to Google, and keeps a copy in a cookie.
        - The ID token must come back with this nonce, which proves it was requested by this
          browser for this sign-in and stops a stolen token from being replayed.
    """

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "token"

    def post(self, request):
        nonce = google.create_nonce()
        response = Response({"nonce": nonce})
        response.set_cookie(
            settings.GOOGLE_NONCE_COOKIE_NAME,
            nonce,
            max_age=settings.GOOGLE_NONCE_LIFETIME,
            path=settings.GOOGLE_NONCE_COOKIE_PATH,
            httponly=True,
            secure=not settings.DEBUG,
            samesite="Strict",
        )
        return response


class GoogleLoginView(PublicView):
    """Signs in with a Google ID token from Google Identity Services on the frontend.
       - A known Google account signs in, an existing account with the same email is linked, and
         a new email creates a verified user account once the terms are accepted.
    """

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = GoogleLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = services.sign_in_with_google(
                credential=serializer.validated_data["credential"],
                nonce=request.COOKIES.get(settings.GOOGLE_NONCE_COOKIE_NAME),
                accept_terms=serializer.validated_data["accept_terms"],
                ip=BaseThrottle().get_ident(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except services.SignInError as error:
            response = _error(error.message, error.code, error.status_code)
            if error.code != "terms_not_accepted":  # that one is retried with the same token
                _clear_nonce_cookie(response)
            return response
        response = _session_response(user)
        _clear_nonce_cookie(response)  # the nonce is used up
        return response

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


# Password reset and password change views
def _client(request):
    return BaseThrottle().get_ident(request), request.META.get("HTTP_USER_AGENT", "")


class PasswordResetRequestView(PublicView):
    """Always gives the same answer, so it cannot be used to find out who has an account."""

    throttle_classes = [ScopedRateThrottle, PasswordResetAccountThrottle]
    throttle_scope = "password_reset_ip"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        user = User.objects.filter(email=email).first()
        ip, user_agent = _client(request)
        services.log_event(user, email, SignInLog.Event.RESET_REQUESTED, ip, user_agent)
        if user:
            # The task sends a link, or a Google notice, or nothing for a deactivated account
            queue_email(tasks.send_password_reset_email, str(user.id))
        return Response(
            {"message": "If an account exists for this address, we have sent an email."},
            status=status.HTTP_202_ACCEPTED,
        )


class PasswordResetConfirmView(PublicView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "token"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)  # the password rules are checked first
        ip, user_agent = _client(request)
        try:
            with transaction.atomic():
                user = tokens.consume_one_time_token(
                    PasswordResetToken, serializer.validated_data["token"]
                )
                if not user.is_active or user.status != Status.ACTIVE:
                    raise tokens.InvalidToken  # nothing is saved, the token is not used up
                user.set_password(serializer.validated_data["password"])
                user.failed_login_count = 0
                user.locked_until = None  # a reset clears any sign-in lock
                user.save(update_fields=["password", "failed_login_count", "locked_until"])
                tokens.revoke_all_refresh_tokens(user)  # end every session
                services.log_event(
                    user, user.email, SignInLog.Event.RESET_COMPLETED, ip, user_agent
                )
                queue_email(tasks.send_password_changed_email, str(user.id))
        except tokens.InvalidToken:
            return _error(
                "This link is invalid, expired or already used. Please ask for a new one.",
                "invalid_token",
                status.HTTP_400_BAD_REQUEST,
            )
        return Response({"message": "Your password has been changed. You can now sign in."})


class PasswordChangeView(APIView):
    """A signed-in user changes their own password."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_change"

    def post(self, request):
        user = request.user
        if not user.has_usable_password():
            return _error(
                "This account signs in with Google and has no password.",
                "no_password_set",
                status.HTTP_400_BAD_REQUEST,
            )
        serializer = PasswordChangeSerializer(data=request.data, context={"user": user})
        serializer.is_valid(raise_exception=True)
        ip, user_agent = _client(request)
        with transaction.atomic():
            user.set_password(serializer.validated_data["new_password"])
            user.save(update_fields=["password"])
            tokens.revoke_all_refresh_tokens(user)  # every other device is signed out
            services.log_event(user, user.email, SignInLog.Event.PASSWORD_CHANGED, ip, user_agent)
            queue_email(tasks.send_password_changed_email, str(user.id))
        response = _session_response(user)  # this device stays signed in with a new session
        response.data["message"] = "Your password has been changed."
        return response


#                      Admin invitation 

class InviteAdminView(APIView):
    """The super admin invites an admin by email.
        - The admin account is created switched off, with no password. The invitation email has a
          link that works once. Inviting the same address again sends a fresh link.
    """

    permission_classes = [IsSuperAdmin]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "admin_invite"

    def post(self, request):
        serializer = InviteAdminSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        full_name = serializer.validated_data["full_name"]
        with transaction.atomic():
            existing = User.objects.select_for_update().filter(email=email).first()
            if existing is None:
                admin = User.objects.create_pending_admin(email, full_name)
                created = True
            elif existing.is_pending_invite:
                admin, created = existing, False  # the invitation is sent again
            else:
                return _error(
                    "An account with this email already exists.",
                    "account_exists",
                    status.HTTP_400_BAD_REQUEST,
                )
            queue_email(tasks.send_admin_invite_email, str(admin.id), request.user.full_name)
        return Response(
            {
                "message": f"An invitation has been sent to {admin.email}.",
                "user": AdminUserSerializer(admin).data,
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class AcceptInviteView(PublicView):
    """The invited admin sets a password. This switches the account on and uses up the link."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "token"

    def post(self, request):
        serializer = AcceptInviteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)  # the password rules are checked first
        ip, user_agent = _client(request)
        try:
            with transaction.atomic():
                user = tokens.consume_one_time_token(
                    AdminInviteToken, serializer.validated_data["token"]
                )
                if not user.is_pending_invite:
                    raise tokens.InvalidToken  # already accepted, or the account was disabled
                user.set_password(serializer.validated_data["password"])
                user.is_active = True
                user.is_email_verified = True  # the invitation email proved the address
                user.save(update_fields=["password", "is_active", "is_email_verified"])
                services.log_event(
                    user, user.email, SignInLog.Event.INVITE_ACCEPTED, ip, user_agent
                )
        except tokens.InvalidToken:
            return _error(
                "This invitation is invalid, expired or already used. "
                "Ask the super admin to send a new one.",
                "invalid_token",
                status.HTTP_400_BAD_REQUEST,
            )
        return Response({"message": "Your account is ready. You can now sign in."})


#                    Admin User management

class UserListView(generics.ListAPIView):
    """The user list for admins: 20 per page, with search, filters and ordering."""

    permission_classes = [IsAdminRole]
    serializer_class = AdminUserSerializer
    pagination_class = UserPagination

    def get_queryset(self):
        query = UserListQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        filters = query.validated_data
        users = User.objects.select_related("profile")
        if text := filters.get("search", "").strip():
            users = users.filter(Q(email__icontains=text) | Q(full_name__icontains=text))
        for field in ("role", "status"):
            if field in filters:
                users = users.filter(**{field: filters[field]})
        if "is_email_verified" in filters:
            users = users.filter(is_email_verified=filters["is_email_verified"] == "true")
        return users.order_by(filters["ordering"], "id")  # "id" keeps pages stable


class UserDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = AdminUserSerializer
    queryset = User.objects.select_related("profile")


class UserStatusView(APIView):
    """Suspend, delete or restore an account. Ends the account's sessions straight away.
       - An admin can manage ordinary users. Only the super admin can manage admins. Nobody can
         change their own account or the super admin's.
    """

    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        serializer = UserStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            services.check_can_manage(request.user, target)
        except services.StatusChangeError as error:
            record_denied(request, error.code)
            return _error(error.message, error.code, status.HTTP_403_FORBIDDEN)
        ip, user_agent = _client(request)
        target = services.set_user_status(
            target, serializer.validated_data["status"], request.user, ip, user_agent
        )
        return Response(AdminUserSerializer(target).data)


#  Account actions for admins


class AccountActionView(APIView):
    """Base for the actions an administrator can take on another account.
       - The same rules as for suspending: an admin can act on ordinary users, only the super admin
         can act on admins, and nobody can act on their own account or the super admin's. 
       - Refusals are recorded in the log. Subclasses fill in `perform`.
    """

    permission_classes = [IsAdminRole]
    throttle_classes = [AdminActionThrottle]

    def perform(self, request, target, ip, user_agent) -> dict:
        raise NotImplementedError

    def post(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        try:
            services.check_can_manage(request.user, target)
        except services.StatusChangeError as error:
            record_denied(request, error.code)
            return _error(error.message, error.code, status.HTTP_403_FORBIDDEN)
        ip, user_agent = _client(request)
        try:
            with transaction.atomic():
                result = self.perform(request, target, ip, user_agent)
        except services.StatusChangeError as error:
            return _error(error.message, error.code, status.HTTP_400_BAD_REQUEST)
        return Response(AccountActionResultSerializer(result).data)


class UserUnlockView(AccountActionView):
    """Lets someone back in who was locked out after too many wrong passwords."""

    def perform(self, request, target, ip, user_agent):
        target = services.unlock_account(target, request.user, ip, user_agent)
        return {"message": f"{target.email} can sign in again.", "user": target}


class UserEndSessionsView(AccountActionView):
    """Signs the person out on every device. They can sign in again with their password."""

    def perform(self, request, target, ip, user_agent):
        count = services.end_sessions(target, request.user, ip, user_agent)
        return {
            "message": f"{target.email} has been signed out everywhere.",
            "user": target,
            "sessions_ended": count,
        }


class UserResendInviteView(AccountActionView):
    """Sends a new invitation to an admin who has not accepted yet. The old link stops working.
       - Only the super admin can invite, so only the super admin can send it again.
    """

    permission_classes = [IsSuperAdmin]
    throttle_classes = [AdminActionThrottle, ScopedRateThrottle]
    throttle_scope = "admin_invite"  # shares the limit of the first invitation

    def perform(self, request, target, ip, user_agent):
        services.check_can_resend_invite(target)
        services.log_invite_resent(target, request.user, ip, user_agent)
        queue_email(tasks.send_admin_invite_email, str(target.id), request.user.full_name)
        return {"message": f"A new invitation has been sent to {target.email}.", "user": target}