import logging
from smtplib import SMTPException
from django.utils import timezone
from celery import Task, shared_task
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from apps.common.models import SystemSettings

from . import tokens
from .models import User, SignInLog

logger = logging.getLogger(__name__)


# Helper functions for sending emails and generating links
def _send(to: str, subject: str, template: str, context: dict) -> None:
    context = {"site_name": "Fake News Detector", **context}
    text = render_to_string(f"accounts/email/{template}.txt", context)
    html = render_to_string(f"accounts/email/{template}.html", context)
    message = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [to])
    message.attach_alternative(html, "text/html")
    message.send()


# Helper function to generate a link with a token for email verification, password reset, and admin invites
def _link(path: str, raw_token: str) -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}/{path}?token={raw_token}"


class EmailTask(Task):
    """An email task that records the failure when every retry has failed."""

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        logger.error("Email task %s failed for %s: %s", self.name, args, exc)
        
        
# Retry configuration for Celery tasks that send emails
_RETRY = {
    "autoretry_for": (SMTPException, OSError),
    "retry_backoff": 30,
    "max_retries": 4,
    "acks_late": True,
}


# Celery task for sending email cerification
@shared_task(bind=True, base=EmailTask, **_RETRY)
def send_verification_email(self, user_id: str) -> None:
    user = User.objects.get(pk=user_id)
    if user.is_email_verified:
        return
    raw = tokens.create_verification_token(user)
    _send(
        user.email,
        "Verify your email address",
        "verify_email",
        {"name": user.full_name, "link": _link("verify-email", raw), "hours": SystemSettings.load().verification_link_hours},
    )


# Celery task for sending password reset email
@shared_task(bind=True, base=EmailTask, **_RETRY)
def send_password_reset_email(self, user_id: str) -> None:
    user = User.objects.get(pk=user_id)
    if not user.is_active or user.status != "active":
        return  # no link for a deactivated account
    if not user.has_usable_password():
        # A Google account has no password to reset
        _send(user.email, "Sign in with Google", "google_account", {"name": user.full_name})
        return
    raw = tokens.create_reset_token(user)
    _send(
        user.email,
        "Reset your password",
        "reset_password",
        {"name": user.full_name, "link": _link("reset-password", raw), "minutes": SystemSettings.load().reset_link_minutes},
    )

# Celery task for sending password changed email
@shared_task(bind=True, base=EmailTask, **_RETRY)
def send_password_changed_email(self, user_id: str) -> None:
    user = User.objects.get(pk=user_id)
    when = timezone.localtime().strftime("%d %B %Y at %H:%M")
    _send(
        user.email,
        "Your password was changed",
        "password_changed",
        {"name": user.full_name, "when": when},
    )

# Celery task for sending admin invite email
@shared_task(bind=True, base=EmailTask, **_RETRY)
def send_admin_invite_email(self, user_id: str, invited_by_name: str) -> None:
    user = User.objects.get(pk=user_id)
    if user.is_active:
        return 
    raw = tokens.create_invite_token(user)
    _send(
        user.email,
        "You have been invited as an administrator",
        "admin_invite",
        {
            "name": user.full_name,
            "invited_by": invited_by_name,
            "link": _link("accept-invite", raw),
            "hours": SystemSettings.load().invite_link_hours,
        },
    )


# Celery task for purging old tokens
@shared_task
def purge_old_tokens() -> int:
    deleted = tokens.purge_old_tokens()
    logger.info("Deleted %s old tokens", deleted)
    return deleted


@shared_task
def purge_old_sign_in_logs() -> int:
    cutoff = timezone.now() - SystemSettings.load().log_retention
    deleted = SignInLog.objects.filter(created_at__lt=cutoff).delete()[0]
    logger.info("Deleted %s old sign-in log rows", deleted)
    return deleted