from django.conf import settings
from django.db import transaction
from django.utils import timezone
from apps.common.models import SystemSettings
from .models import SignInLog, Status, User
from . import tokens
from .google import (
    GoogleNotConfigured,
    GoogleTokenError,
    clean_picture_url,
    consume_nonce,
    restore_nonce,
    verify_google_id_token,
)
from .validators import validate_full_name


class SignInError(Exception):
    def __init__(self, code: str, message: str, status_code: int):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


INVALID = SignInError("invalid_credentials", "The email or password is incorrect.", 401)


def locked_error(minutes: int) -> SignInError:
    word = "minute" if minutes == 1 else "minutes"
    return SignInError(
        "account_locked",
        f"Too many failed attempts. Please try again in {minutes} {word}.",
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


def _log(user, email, success, reason, ip, user_agent, method=SignInLog.Method.PASSWORD):
    SignInLog.objects.create(
        user=user,
        email_attempted=email[:254],
        method=method,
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
        remaining = max(1, -(-int((user.locked_until - now).total_seconds()) // 60))
        return None, locked_error(remaining)

    if not user.check_password(password):
        user.failed_login_count += 1
        rules = SystemSettings.load()
        if user.failed_login_count >= rules.login_max_failures:
            user.failed_login_count = 0
            user.locked_until = now + rules.lock_duration
            user.save(update_fields=["failed_login_count", "locked_until"])
            _log(user, email, False, "locked_out", ip, user_agent)  # the lock event
            return None, locked_error(rules.login_lock_minutes)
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


GOOGLE_FAILED = SignInError(
    "google_sign_in_failed", "Google sign-in failed. Please try again.", 401
)
GOOGLE_EMAIL_UNVERIFIED = SignInError(
    "google_email_not_verified", "Google has not verified this email address.", 403
)
GOOGLE_MISMATCH = SignInError(
    "google_account_mismatch",
    "This email is already linked to a different Google account.",
    403,
)
GOOGLE_UNAVAILABLE = SignInError(
    "google_unavailable", "Google sign-in is not available right now.", 503
)
TERMS_REQUIRED = SignInError(
    "terms_not_accepted",
    "You must accept the terms of use and the privacy notice to create an account.",
    400,
)
INVITE_PENDING = SignInError(
    "invite_pending", "Please accept your invitation from the email first.", 403
)


def _display_name(claims, email):
    """A valid full name from the Google profile, or a safe fallback."""
    candidates = [
        claims.get("name"),
        email.split("@")[0].replace(".", " ").replace("_", " ").title(),
    ]
    for candidate in candidates:
        name = " ".join(str(candidate or "").split())[:100].strip()
        try:
            validate_full_name(name)
        except Exception:  
            continue
        return name
    return "Google User"


def _google_attempt(claims, accept_terms, nonce, ip, user_agent):
    """Returns (user, None) or (None, error). Never raises, so the log is always saved."""
    google = SignInLog.Method.GOOGLE
    email = str(claims.get("email", "")).strip().lower()
    subject = str(claims.get("sub", ""))
    if not consume_nonce(claims.get("nonce"), nonce):
        _log(None, email, False, "invalid_nonce", ip, user_agent, google)
        return None, GOOGLE_FAILED
    if not email or not subject:
        _log(None, email, False, "invalid_token", ip, user_agent, google)
        return None, GOOGLE_FAILED
    if claims.get("email_verified") is not True:
        _log(None, email, False, "google_email_unverified", ip, user_agent, google)
        return None, GOOGLE_EMAIL_UNVERIFIED
    

    user = User.objects.select_for_update().filter(google_subject=subject).first()
    if user is None:
        user = User.objects.select_for_update().filter(email=email).first()

    if user is None:
        if not accept_terms:
            _log(None, email, False, "terms_not_accepted", ip, user_agent, google)
            restore_nonce(claims["nonce"])  # the same token is sent again with the terms
            return None, TERMS_REQUIRED
        user = User.objects.create_user(
            email,
            _display_name(claims, email),
            None,  # no password: this account signs in with Google
            is_email_verified=True,  # Google verified the address
            google_subject=subject,
            privacy_accepted_at=timezone.now(),
        )
    else:
        if not user.is_active or user.status != Status.ACTIVE:
            pending = user.role != "user" and not user.is_active and user.status == Status.ACTIVE
            reason = (
                "invite_pending" if pending and not user.has_usable_password() else "deactivated"
            )
            _log(user, email, False, reason, ip, user_agent, google)
            return None, (INVITE_PENDING if reason == "invite_pending" else DEACTIVATED)
        if user.google_subject and user.google_subject != subject:
            _log(user, email, False, "google_mismatch", ip, user_agent, google)
            return None, GOOGLE_MISMATCH
        if not user.google_subject:
            user.google_subject = subject  # link to the existing account
            if not user.is_email_verified:
                # Someone may have registered this address with a password they chose, before
                # its owner proved it. The password is removed and every session ended.
                user.set_unusable_password()
                user.is_email_verified = True
                tokens.revoke_all_refresh_tokens(user)

    user.last_login = timezone.now()
    user.save()
    picture = clean_picture_url(claims.get("picture"))
    if picture and user.profile.picture_url != picture:
        user.profile.picture_url = picture
        user.profile.save(update_fields=["picture_url", "updated_at"])
    _log(user, email, True, None, ip, user_agent, google)
    return user, None


def sign_in_with_google(*, credential, nonce, accept_terms=False, ip=None, user_agent=""):
    try:
        claims = verify_google_id_token(credential)
    except GoogleNotConfigured:
        raise GOOGLE_UNAVAILABLE from None
    except GoogleTokenError:
        _log(None, "", False, "invalid_token", ip, user_agent, SignInLog.Method.GOOGLE)
        raise GOOGLE_FAILED from None
    with transaction.atomic():
        user, error = _google_attempt(claims, accept_terms, nonce, ip, user_agent)
    if error:
        raise error
    return user


def log_event( user, email, event, ip=None, user_agent="", success=True, reason=None, actor=None, detail=""):
    """Record an account event: password events, refused requests, status changes."""
    SignInLog.objects.create(
        user=user,
        actor=actor,
        email_attempted=(email or "")[:254],
        method=SignInLog.Method.PASSWORD,
        event=event,
        success=success,
        failure_reason=reason,
        detail=detail[:200],
        ip_address=ip,
        user_agent=(user_agent or "")[:255],
    )

class StatusChangeError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message

def check_can_manage(actor, target) -> None:
    """Who may switch whose account on or off. Raises StatusChangeError if the actor may not."""
    if actor.pk == target.pk:
        raise StatusChangeError("cannot_manage_self", "You cannot change your own account status.")
    if target.role == "super_admin":
        raise StatusChangeError("not_allowed", "The super admin account cannot be changed here.")
    if actor.role != "super_admin" and target.role != "user":
        raise StatusChangeError("not_allowed", "Only the super admin can manage admin accounts.")


def set_user_status(target, new_status, actor, ip=None, user_agent=""):
    """Suspend, delete or restore an account.
       - Leaving the active state ends every session of the account at once. An invited admin who
         has not set a password stays switched off when restored, until the invitation is accepted.
    """
    with transaction.atomic():
        target = User.objects.select_for_update().get(pk=target.pk)
        old = target.status
        target.status = new_status
        target.is_active = new_status == Status.ACTIVE and (
            target.has_usable_password() or bool(target.google_subject)
        )
        target.save(update_fields=["status", "is_active"])
        if new_status != Status.ACTIVE:
            tokens.revoke_all_refresh_tokens(target)
        log_event(
            target,
            target.email,
            SignInLog.Event.STATUS_CHANGED,
            ip,
            user_agent,
            actor=actor,
            detail=f"{old} -> {new_status}",
        )
    return target


def unlock_account(target, actor, ip=None, user_agent=""):
    """Clear a lockout and the count of failed attempts, so the person can try again at once.
       - Raises StatusChangeError("not_locked") if there is nothing to clear.
    """
    with transaction.atomic():
        target = User.objects.select_for_update().get(pk=target.pk)
        if not (target.is_locked or target.failed_login_count):
            raise StatusChangeError("not_locked", "This account is not locked.")
        target.failed_login_count = 0
        target.locked_until = None
        target.save(update_fields=["failed_login_count", "locked_until"])
        log_event(
            target,
            target.email,
            SignInLog.Event.ACCOUNT_UNLOCKED,
            ip,
            user_agent,
            actor=actor,
        )
    return target


def end_sessions(target, actor, ip=None, user_agent=""):
    """Sign the person out everywhere: every refresh token is cancelled.
       - A page that is already open keeps working until its access token expires (15 minutes at the
         most), then cannot renew it. 
      - Returns the number of sessions that were ended.
    """
    with transaction.atomic():
        count = tokens.revoke_all_refresh_tokens(target)
        log_event(
            target,
            target.email,
            SignInLog.Event.SESSIONS_ENDED,
            ip,
            user_agent,
            actor=actor,
            detail=f"{count} session{'' if count == 1 else 's'}",
        )
    return count


def check_can_resend_invite(target):
    """Only an invited admin who has not set a password yet can be sent a new invitation."""
    if not target.is_pending_invite:
        raise StatusChangeError(
            "not_pending_invite", "This account has no invitation waiting to be accepted."
        )


def log_invite_resent(target, actor, ip=None, user_agent=""):
    log_event(
        target,
        target.email,
        SignInLog.Event.INVITE_RESENT,
        ip,
        user_agent,
        actor=actor,
    )