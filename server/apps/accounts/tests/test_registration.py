import re
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import tasks, tokens
from apps.accounts.models import EmailVerificationToken, PasswordResetToken, Role, User

pytestmark = pytest.mark.django_db

REGISTER = "/api/auth/register/"
VERIFY = "/api/auth/verify-email/"
RESEND = "/api/auth/resend-verification/"
VALID = {
    "full_name": "Jane Doe",
    "email": "Jane@Example.com",
    "password": "Sunshine2026",
    "password_confirm": "Sunshine2026",
    "accept_terms": True,
}


@pytest.fixture
def api():
    return APIClient()


def register(api, capture, **changes):
    with capture(execute=True):
        return api.post(REGISTER, {**VALID, **changes}, format="json")


def token_from_outbox(index=-1):
    return re.search(r"token=([\w\-]+)", mail.outbox[index].body).group(1)


# Registration tests
def test_registration_creates_unverified_user_and_sends_email(api, django_capture_on_commit_callbacks):
    response = register(api, django_capture_on_commit_callbacks)
    assert response.status_code == 201
    user = User.objects.get(email="jane@example.com")
    assert user.role == Role.USER and not user.is_email_verified and user.is_active
    assert user.privacy_accepted_at is not None and hasattr(user, "profile")
    assert user.password != VALID["password"] and user.check_password(VALID["password"])
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["jane@example.com"]
    body = response.json()
    assert "'password'" not in str(body) and body["user"]["email"] == "jane@example.com"


def test_email_in_any_case_counts_as_the_same_address(api, django_capture_on_commit_callbacks):
    assert register(api, django_capture_on_commit_callbacks).status_code == 201
    response = register(api, django_capture_on_commit_callbacks, email="JANE@EXAMPLE.COM")
    assert response.status_code == 400 and "email" in response.json()
    assert User.objects.count() == 1


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"password_confirm": "Different2026"}, "password_confirm"),
        ({"password": "Short1", "password_confirm": "Short1"}, "password"),
        ({"password": "onlyletters", "password_confirm": "onlyletters"}, "password"),
        ({"password": "12345678", "password_confirm": "12345678"}, "password"),
        ({"password": "password123", "password_confirm": "password123"}, "password"),
        ({"accept_terms": False}, "accept_terms"),
        ({"email": "not-an-email"}, "email"),
        ({"full_name": "J"}, "full_name"),
        ({"full_name": "Jane<script>"}, "full_name"),
    ],
)
def test_bad_registrations_are_refused(api, django_capture_on_commit_callbacks, changes, field):
    response = register(api, django_capture_on_commit_callbacks, **changes)
    assert response.status_code == 400 and field in response.json()
    assert User.objects.count() == 0 and mail.outbox == []


def test_missing_fields_are_refused(api):
    response = api.post(REGISTER, {}, format="json")
    assert response.status_code == 400
    assert set(response.json()) >= {"full_name", "email", "password", "password_confirm"}


def test_the_account_is_kept_when_the_queue_is_down(
    api, monkeypatch, django_capture_on_commit_callbacks
):
    def broken(*args, **kwargs):
        raise ConnectionError("Redis is down")

    monkeypatch.setattr(tasks.send_verification_email, "delay", broken)
    response = register(api, django_capture_on_commit_callbacks)
    assert response.status_code == 201 and User.objects.filter(email="jane@example.com").exists()


def test_registration_is_limited_to_ten_per_hour(api):
    for number in range(10):
        bad = {**VALID, "email": f"u{number}@example.com", "accept_terms": False}
        api.post(REGISTER, bad, format="json")
    assert api.post(REGISTER, VALID, format="json").status_code == 429


def test_a_bad_authorization_header_does_not_block_registration(
    api, django_capture_on_commit_callbacks
):
    api.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
    assert register(api, django_capture_on_commit_callbacks).status_code == 201


# Verification tests
def test_verification_link_verifies_the_account_once(api, django_capture_on_commit_callbacks):
    register(api, django_capture_on_commit_callbacks)
    raw = token_from_outbox()
    assert api.post(VERIFY, {"token": raw}, format="json").status_code == 200
    assert User.objects.get(email="jane@example.com").is_email_verified
    again = api.post(VERIFY, {"token": raw}, format="json")
    assert again.status_code == 400 and again.json()["code"] == "invalid_token"


@pytest.mark.parametrize("token", ["", "nonsense", "a" * 43])
def test_bad_tokens_leave_the_account_unchanged(api, django_capture_on_commit_callbacks, token):
    register(api, django_capture_on_commit_callbacks)
    response = api.post(VERIFY, {"token": token}, format="json")
    assert response.status_code == 400
    assert not User.objects.get(email="jane@example.com").is_email_verified


def test_expired_link_is_refused(api, django_capture_on_commit_callbacks):
    register(api, django_capture_on_commit_callbacks)
    raw = token_from_outbox()
    EmailVerificationToken.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
    assert api.post(VERIFY, {"token": raw}, format="json").status_code == 400
    assert not User.objects.get(email="jane@example.com").is_email_verified


# Resending tests
def test_resend_sends_a_new_link_and_cancels_the_old_one(api, django_capture_on_commit_callbacks):
    register(api, django_capture_on_commit_callbacks)
    old = token_from_outbox()
    with django_capture_on_commit_callbacks(execute=True):
        response = api.post(RESEND, {"email": "JANE@example.com"}, format="json")
    assert response.status_code == 202 and len(mail.outbox) == 2
    assert api.post(VERIFY, {"token": old}, format="json").status_code == 400
    assert api.post(VERIFY, {"token": token_from_outbox()}, format="json").status_code == 200


def test_resend_gives_the_same_answer_for_unknown_and_verified_addresses(api, django_capture_on_commit_callbacks):
    register(api, django_capture_on_commit_callbacks)
    api.post(VERIFY, {"token": token_from_outbox()}, format="json")
    sent = len(mail.outbox)
    with django_capture_on_commit_callbacks(execute=True):
        unknown = api.post(RESEND, {"email": "nobody@example.com"}, format="json")
        verified = api.post(RESEND, {"email": "jane@example.com"}, format="json")
    assert unknown.status_code == verified.status_code == 202
    assert unknown.json() == verified.json() and len(mail.outbox) == sent


def test_resend_is_limited_to_three_per_hour_for_one_account(api, django_capture_on_commit_callbacks):
    register(api, django_capture_on_commit_callbacks)
    codes = [
        api.post(RESEND, {"email": "jane@example.com"}, format="json").status_code
        for _ in range(4)
    ]
    assert codes == [202, 202, 202, 429]
    # a different address has its own count
    assert api.post(RESEND, {"email": "other@example.com"}, format="json").status_code == 202


def test_resend_needs_an_email(api):
    assert api.post(RESEND, {}, format="json").status_code == 400


def test_a_verification_token_cannot_be_used_as_a_reset_token(
    api, django_capture_on_commit_callbacks
):
    register(api, django_capture_on_commit_callbacks)
    with pytest.raises(tokens.InvalidToken):
        tokens.consume_one_time_token(PasswordResetToken, token_from_outbox())