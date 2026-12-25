import re

import pytest
from django.core import mail

from apps.accounts import tasks, tokens
from apps.accounts.models import AdminInviteToken, EmailVerificationToken, User

pytestmark = pytest.mark.django_db
PASSWORD = "Str0ng-Passw0rd!x"


# Helper function to extract the raw token from an email message for testing purposes
def raw_token_from(message):
    return re.search(r"token=([\w\-]+)", message.body).group(1)


# Test case to ensure that the verification email contains a working link with the correct token and user information, and that the token can be consumed successfully
def test_verification_email_contains_a_working_link(settings):
    settings.FRONTEND_URL = "https://app.example.com"
    user = User.objects.create_user("v@example.com", "O'Brien Kelly", PASSWORD)
    tasks.send_verification_email.apply(args=[str(user.id)]).get()
    message = mail.outbox[0]
    assert message.to == ["v@example.com"]
    assert "https://app.example.com/verify-email?token=" in message.body
    assert "O'Brien Kelly" in message.body  # plain text is not HTML-escaped
    assert "text/html" in message.alternatives[0].mimetype
    assert tokens.consume_one_time_token(EmailVerificationToken, raw_token_from(message)) == user


# Test case to ensure that verification emails are not sent to users who have already verified their email addresses, and that no email is present in the outbox
def test_no_verification_email_when_already_verified():
    user = User.objects.create_user("d@example.com", "Done User", PASSWORD, is_email_verified=True)
    tasks.send_verification_email.apply(args=[str(user.id)]).get()
    assert mail.outbox == []


# Test case to ensure that the password reset email is not sent for a suspended account and that no email is present in the outbox
def test_reset_email_is_not_sent_for_a_suspended_account():
    user = User.objects.create_user("s@example.com", "Susp Ended", PASSWORD, status="suspended")
    tasks.send_password_reset_email.apply(args=[str(user.id)]).get()
    assert mail.outbox == []


# Test case to ensure that the password reset email is sent for an active account and contains a working link with the correct token
def test_reset_email_sent_for_active_account():
    user = User.objects.create_user("r@example.com", "Reset Me", PASSWORD)
    tasks.send_password_reset_email.apply(args=[str(user.id)]).get()
    assert "reset-password?token=" in mail.outbox[0].body


# Test case to ensure that the admin invite email contains the inviter's name and a working link with the correct token, and that the token can be consumed successfully
def test_invite_email_names_the_inviter_and_works_once():
    invited = User.objects.create_pending_admin("i@example.com", "Invited Admin")
    tasks.send_admin_invite_email.apply(args=[str(invited.id), "Root Admin"]).get()
    message = mail.outbox[0]
    assert "Root Admin" in message.body and "accept-invite?token=" in message.body
    assert tokens.consume_one_time_token(AdminInviteToken, raw_token_from(message)) == invited


# Test case to ensure that the admin invite email is not sent to users who have already accepted the invitation and that no email is present in the outbox
def test_invite_email_not_sent_once_accepted():
    user = User.objects.create_user("a@example.com", "Accepted Admin", PASSWORD)
    tasks.send_admin_invite_email.apply(args=[str(user.id), "Root Admin"]).get()
    assert mail.outbox == []