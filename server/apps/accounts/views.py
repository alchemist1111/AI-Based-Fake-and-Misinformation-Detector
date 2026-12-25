import logging
from django.db import transaction
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from . import tasks, tokens
from .models import EmailVerificationToken, User
from .serializers import (
    RegisterSerializer,
    ResendVerificationSerializer,
    UserSerializer,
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