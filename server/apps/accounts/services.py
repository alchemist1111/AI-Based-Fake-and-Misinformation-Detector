from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import SignInLog, Status, User


class SignInError(Exception):
    def __init__(self, code: str, message: str, status_code: int):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


INVALID = SignInError("invalid_credentials", "The email or password is incorrect.", 401)
LOCKED = SignInError(
    "account_locked",
    "Too many failed attempts. Please try again in 15 minutes.",
    429,
)
NOT_VERIFIED = SignInError(
    "email_not_verified",
    "Please verify your email address first. You can ask for a new verification email.",
    403,
)
DEACTIVATED = SignInError(
    "account_deactivated",
    "This account has been deactivated. Please contact the administrator.",
    403,
)


def _log(user, email, success, reason, ip, user_agent):
    SignInLog.objects.create(
        user=user,
        email_attempted=email[:254],
        method=SignInLog.Method.PASSWORD,
        success=success,
        failure_reason=reason,
        ip_address=ip,
        user_agent=(user_agent or "")[:255],
    )


def _attempt(email, password, ip, user_agent):
    """Returns (user, None) on success or (None, error). 
      - Never raises, so the log and the failure count are saved even when the attempt fails.
    """
    now = timezone.now()
    user = User.objects.select_for_update().filter(email=email).first()

    if user is None:
        User().set_password(password)  # the same work as a real check, so timing does not tell
        _log(None, email, False, "unknown_email", ip, user_agent)
        return None, INVALID

    if user.is_locked:
        _log(user, email, False, "locked", ip, user_agent)
        return None, LOCKED

    if not user.check_password(password):
        user.failed_login_count += 1
        if user.failed_login_count >= settings.LOGIN_MAX_FAILURES:
            user.failed_login_count = 0
            user.locked_until = now + settings.LOGIN_LOCK_DURATION
            user.save(update_fields=["failed_login_count", "locked_until"])
            _log(user, email, False, "locked_out", ip, user_agent)  # the lock event
            return None, LOCKED
        user.save(update_fields=["failed_login_count"])
        _log(user, email, False, "wrong_password", ip, user_agent)
        return None, INVALID

    # The password is right. These checks come after it, so they tell nothing to a guesser.
    if not user.is_active or user.status != Status.ACTIVE:
        _log(user, email, False, "deactivated", ip, user_agent)
        return None, DEACTIVATED
    if not user.is_email_verified:
        _log(user, email, False, "unverified", ip, user_agent)
        return None, NOT_VERIFIED

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login = now
    user.save(update_fields=["failed_login_count", "locked_until", "last_login"])
    _log(user, email, True, None, ip, user_agent)
    return user, None


def sign_in_with_password(*, email, password, ip=None, user_agent=""):
    email = (email or "").strip().lower()
    with transaction.atomic():
        user, error = _attempt(email, password, ip, user_agent)
    if error:
        raise error
    return user


def log_event(user, email, event, ip=None, user_agent="", success=True):
    """Record a password event (reset requested, reset completed, password changed)."""
    SignInLog.objects.create(
        user=user,
        email_attempted=(email or "")[:254],
        method=SignInLog.Method.PASSWORD,
        event=event,
        success=success,
        ip_address=ip,
        user_agent=(user_agent or "")[:255],
    )
