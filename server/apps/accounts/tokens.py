import hashlib
import secrets

from django.conf import settings
from apps.common.models import SystemSettings
from django.db import transaction
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from .models import AdminInviteToken, EmailVerificationToken, PasswordResetToken


# Custom exception for invalid tokens
class InvalidToken(Exception):
    """The token is unknown, expired or already used. The reason is not given to the caller."""

# One-time token management functions for email verification, password reset, and admin invites
# Token hashing function
def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


# Revoke all unused user tokens function
def revoke_user_tokens(model, user) -> int:
    """Cancel every unused token of this kind for the user (a new request cancels the old ones)."""
    return model.objects.filter(user=user, used_at__isnull=True).update(used_at=timezone.now())


# Create a one-time token function
def create_one_time_token(model, user, lifetime) -> str:
    """Create a token and return the raw value. It goes in the email and is not stored."""
    with transaction.atomic():
        revoke_user_tokens(model, user)
        raw = secrets.token_urlsafe(32)
        model.objects.create(
            user=user, token_hash=hash_token(raw), expires_at=timezone.now() + lifetime
        )
    return raw

# Consume a one-time token function
def consume_one_time_token(model, raw: str):
    """Use a token and return its user. Call inside the same transaction as the change it allows so a token cannot be used twice."""
    with transaction.atomic():
        record = (
            model.objects.select_for_update()
            .select_related("user")
            .filter(token_hash=hash_token(raw or ""))
            .first()
        )
        if record is None or not record.is_valid:
            raise InvalidToken
        record.used_at = timezone.now()
        record.save(update_fields=["used_at"])
        return record.user

# Email verification token functions
def create_verification_token(user) -> str:
    return create_one_time_token(
        EmailVerificationToken, user, SystemSettings.load().verification_lifetime
    )


# Password reset token functions
def create_reset_token(user) -> str:
    return create_one_time_token(PasswordResetToken, user, SystemSettings.load().reset_lifetime)


# Admin invite token functions
def create_invite_token(user) -> str:
    return create_one_time_token(AdminInviteToken, user, SystemSettings.load().invite_lifetime)


# Purge old tokens function
def purge_old_tokens() -> int:
    """Delete tokens that expired more than the retention time ago."""
    cutoff = timezone.now() - settings.TOKEN_RETENTION
    deleted = 0
    for model in (EmailVerificationToken, PasswordResetToken, AdminInviteToken):
        deleted += model.objects.filter(expires_at__lt=cutoff).delete()[0]
    return deleted


# JWT login tokens management functions
def refresh_lifetime(role: str):
    """How long someone can be inactive before they must sign in again (a system setting)."""
    return SystemSettings.load().session_lifetime(role)

# Issue a new access and refresh token pair function
def issue_login_tokens(user) -> dict:
    """A new access and refresh token pair. The refresh lifetime depends on the user's role."""
    refresh = RefreshToken.for_user(user)
    refresh.set_exp(lifetime=refresh_lifetime(user.role))
    refresh["role"] = user.role
    access = refresh.access_token
    access["role"] = user.role
    return {"access": str(access), "refresh": str(refresh)}


# Revoke a refresh token function
def revoke_refresh_token(raw_refresh: str) -> None:
    """Sign out: the refresh token can no longer be used. A bad token is ignored."""
    try:
        RefreshToken(raw_refresh).blacklist()
    except Exception:
        pass


# Revoke all refresh tokens for a user function
def revoke_all_refresh_tokens(user) -> int:
    """End every open session of the user (password reset, password change, suspension)."""
    count = 0
    for token in OutstandingToken.objects.filter(user=user):
        _, created = BlacklistedToken.objects.get_or_create(token=token)
        count += int(created)
    return count