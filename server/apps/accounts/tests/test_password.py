import logging
import re
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import tasks, tokens
from apps.accounts.models import EmailVerificationToken, PasswordResetToken, SignInLog, User

pytestmark = pytest.mark.django_db

REQUEST = "/api/auth/password-reset/request/"
CONFIRM = "/api/auth/password-reset/confirm/"
CHANGE = "/api/auth/password/change/"
LOGIN = "/api/auth/login/"
REFRESH = "/api/auth/refresh/"
OLD = "Sunshine2026"
NEW = "Rainfall2027"


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def user():
    return User.objects.create_user("jane@example.com", "Jane Doe", OLD, is_email_verified=True)


def ask_for_reset(api, capture, email="jane@example.com"):
    with capture(execute=True):
        return api.post(REQUEST, {"email": email}, format="json")


def reset_token():
    return re.search(r"token=([\w\-]+)", mail.outbox[-1].body).group(1)


def confirm(api, token, password=NEW, confirm_password=None):
    body = {
        "token": token,
        "password": password,
        "password_confirm": confirm_password or password,
    }
    return api.post(CONFIRM, body, format="json")


def sign_in(client, password):
    return client.post(LOGIN, {"email": "jane@example.com", "password": password}, format="json")


# Asking for a reset 

def test_reset_request_sends_a_link(api, user, django_capture_on_commit_callbacks):
    response = ask_for_reset(api, django_capture_on_commit_callbacks, "JANE@example.com")
    assert response.status_code == 202
    assert len(mail.outbox) == 1 and "reset-password?token=" in mail.outbox[0].body
    entry = SignInLog.objects.get(event="reset_requested")
    assert entry.user == user and entry.success


def test_the_answer_is_the_same_for_every_kind_of_address(
    api, user, django_capture_on_commit_callbacks
):
    User.objects.create_user("susp@example.com", "Susp Ended", OLD, status="suspended")
    answers = [
        ask_for_reset(api, django_capture_on_commit_callbacks, email)
        for email in ("jane@example.com", "nobody@example.com", "susp@example.com")
    ]
    assert {a.status_code for a in answers} == {202}
    assert len({str(a.json()) for a in answers}) == 1
    assert len(mail.outbox) == 1  # only the active account got an email


def test_unknown_address_is_logged_without_a_user(api, django_capture_on_commit_callbacks):
    ask_for_reset(api, django_capture_on_commit_callbacks, "nobody@example.com")
    entry = SignInLog.objects.get(event="reset_requested")
    assert entry.user is None and entry.email_attempted == "nobody@example.com"


def test_google_account_gets_a_notice_not_a_link(api, django_capture_on_commit_callbacks):
    User.objects.create_user("g@example.com", "Google User", None, is_email_verified=True)
    ask_for_reset(api, django_capture_on_commit_callbacks, "g@example.com")
    body = mail.outbox[0].body
    assert "signs in with Google" in body and "token=" not in body
    assert not PasswordResetToken.objects.exists()


def test_unverified_account_can_reset_and_stays_unverified(
    api, django_capture_on_commit_callbacks
):
    unverified = User.objects.create_user("u@example.com", "Un Verified", OLD)
    ask_for_reset(api, django_capture_on_commit_callbacks, "u@example.com")
    assert confirm(api, reset_token()).status_code == 200
    unverified.refresh_from_db()
    assert unverified.check_password(NEW) and not unverified.is_email_verified


def test_a_new_request_cancels_the_earlier_link(api, user, django_capture_on_commit_callbacks):
    ask_for_reset(api, django_capture_on_commit_callbacks)
    first = reset_token()
    ask_for_reset(api, django_capture_on_commit_callbacks)
    assert confirm(api, first).status_code == 400
    assert confirm(api, reset_token()).status_code == 200


def test_three_requests_per_hour_for_one_account(api, user, django_capture_on_commit_callbacks):
    codes = [ask_for_reset(api, django_capture_on_commit_callbacks).status_code for _ in range(4)]
    assert codes == [202, 202, 202, 429]
    other = ask_for_reset(api, django_capture_on_commit_callbacks, "other@example.com")
    assert other.status_code == 202


def test_ten_requests_per_hour_from_one_address(api, django_capture_on_commit_callbacks):
    codes = [
        ask_for_reset(api, django_capture_on_commit_callbacks, f"u{n}@example.com").status_code
        for n in range(11)
    ]
    assert codes == [202] * 10 + [429]


def test_the_reset_request_needs_an_email(api):
    assert api.post(REQUEST, {}, format="json").status_code == 400


# Using the link 

def test_reset_changes_the_password_and_ends_every_session(
    api, user, django_capture_on_commit_callbacks
):
    other_device = APIClient()
    assert sign_in(other_device, OLD).status_code == 200
    ask_for_reset(api, django_capture_on_commit_callbacks)
    token = reset_token()
    with django_capture_on_commit_callbacks(execute=True):
        response = confirm(api, token)
    assert response.status_code == 200
    assert sign_in(APIClient(), OLD).status_code == 401
    assert sign_in(APIClient(), NEW).status_code == 200
    assert other_device.post(REFRESH).status_code == 401  # the other session is over
    assert "password was changed" in mail.outbox[-1].body
    assert SignInLog.objects.filter(event="reset_completed", user=user).count() == 1


def test_a_link_works_only_once(api, user, django_capture_on_commit_callbacks):
    ask_for_reset(api, django_capture_on_commit_callbacks)
    token = reset_token()
    assert confirm(api, token).status_code == 200
    again = confirm(api, token, password="Another2028")
    assert again.status_code == 400 and again.json()["code"] == "invalid_token"
    assert sign_in(APIClient(), NEW).status_code == 200


def test_reset_clears_the_sign_in_lock(api, user, django_capture_on_commit_callbacks):
    for _ in range(5):
        sign_in(APIClient(), "Wrong-Passw0rd")
    user.refresh_from_db()
    assert user.is_locked
    ask_for_reset(api, django_capture_on_commit_callbacks)
    assert confirm(api, reset_token()).status_code == 200
    user.refresh_from_db()
    assert not user.is_locked and user.failed_login_count == 0
    assert sign_in(APIClient(), NEW).status_code == 200


@pytest.mark.parametrize(
    ("password", "confirm_password"),
    [("Short1", "Short1"), ("onlyletters", "onlyletters"), (NEW, "Different2027")],
)
def test_a_bad_new_password_leaves_the_link_usable(
    api, user, django_capture_on_commit_callbacks, password, confirm_password
):
    ask_for_reset(api, django_capture_on_commit_callbacks)
    token = reset_token()
    assert confirm(api, token, password, confirm_password).status_code == 400
    user.refresh_from_db()
    assert user.check_password(OLD)
    assert confirm(api, token).status_code == 200  # the same link still works


@pytest.mark.parametrize("token", ["", "nonsense", "a" * 43])
def test_bad_links_change_nothing(api, user, token):
    response = confirm(api, token)
    assert response.status_code == 400
    user.refresh_from_db()
    assert user.check_password(OLD)


def test_expired_link_is_refused(api, user, django_capture_on_commit_callbacks):
    ask_for_reset(api, django_capture_on_commit_callbacks)
    token = reset_token()
    PasswordResetToken.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
    assert confirm(api, token).json()["code"] == "invalid_token"


def test_a_verification_link_cannot_reset_a_password(api, user):
    raw = tokens.create_verification_token(user)
    assert confirm(api, raw).status_code == 400
    assert EmailVerificationToken.objects.filter(used_at__isnull=True).exists()


def test_a_link_issued_before_suspension_no_longer_works(
    api, user, django_capture_on_commit_callbacks
):
    ask_for_reset(api, django_capture_on_commit_callbacks)
    token = reset_token()
    User.objects.filter(pk=user.pk).update(status="suspended")
    assert confirm(api, token).status_code == 400
    assert PasswordResetToken.objects.filter(used_at__isnull=True).exists()  # not used up


def test_no_token_or_password_reaches_the_sign_in_log(
    api, user, django_capture_on_commit_callbacks
):
    ask_for_reset(api, django_capture_on_commit_callbacks)
    token = reset_token()
    confirm(api, token)
    for entry in SignInLog.objects.all():
        text = " ".join(str(value) for value in vars(entry).values())
        assert token not in text and NEW not in text and OLD not in text


# Changing the password while signed in

def signed_in(user_email="jane@example.com", password=OLD):
    client = APIClient()
    response = client.post(LOGIN, {"email": user_email, "password": password}, format="json")
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
    return client


def change(client, current=OLD, new=NEW, confirm_new=None):
    body = {
        "current_password": current,
        "new_password": new,
        "new_password_confirm": confirm_new or new,
    }
    return client.post(CHANGE, body, format="json")


def test_change_needs_a_signed_in_user(api):
    assert change(api).status_code == 401


def test_change_password(user, django_capture_on_commit_callbacks):
    this_device = signed_in()
    other_device = APIClient()
    sign_in(other_device, OLD)
    with django_capture_on_commit_callbacks(execute=True):
        response = change(this_device)
    assert response.status_code == 200 and "access" in response.json()
    assert other_device.post(REFRESH).status_code == 401  # other devices are signed out
    assert this_device.post(REFRESH).status_code == 200  # this device keeps a new session
    assert sign_in(APIClient(), OLD).status_code == 401
    assert sign_in(APIClient(), NEW).status_code == 200
    assert "password was changed" in mail.outbox[-1].body
    assert SignInLog.objects.filter(event="password_changed", user=user).count() == 1


def test_wrong_current_password_is_refused(user):
    response = change(signed_in(), current="Wrong-Passw0rd")
    assert response.status_code == 400 and "current_password" in response.json()
    user.refresh_from_db()
    assert user.check_password(OLD)


@pytest.mark.parametrize(
    ("new", "confirm_new", "field"),
    [
        ("Short1", "Short1", "new_password"),
        ("onlyletters", "onlyletters", "new_password"),
        (NEW, "Different2027", "new_password_confirm"),
        (OLD, OLD, "new_password"),
    ],
)
def test_bad_new_passwords_are_refused(user, new, confirm_new, field):
    response = change(signed_in(), new=new, confirm_new=confirm_new)
    assert response.status_code == 400 and field in response.json()
    user.refresh_from_db()
    assert user.check_password(OLD)


def test_a_google_account_has_no_password_to_change():
    google = User.objects.create_user("g@example.com", "Google User", None, is_email_verified=True)
    from rest_framework_simplejwt.tokens import RefreshToken

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(google).access_token}")
    response = change(client)
    assert response.status_code == 400 and response.json()["code"] == "no_password_set"


def test_password_change_is_limited_to_five_per_hour(user):
    client = signed_in()
    codes = [change(client, current="Wrong-Passw0rd").status_code for _ in range(5)]
    assert set(codes) == {400}
    assert change(client, current="Wrong-Passw0rd").status_code == 429


# Email failures

def test_a_failed_email_task_is_recorded(caplog):
    with caplog.at_level(logging.ERROR):
        tasks.send_password_reset_email.on_failure(
            ConnectionError("mail server down"), "id", ["user-id"], {}, None
        )
    assert "failed" in caplog.text and "mail server down" in caplog.text