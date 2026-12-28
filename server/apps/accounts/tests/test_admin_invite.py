import re
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import AdminInviteToken, SignInLog, User

pytestmark = pytest.mark.django_db

INVITE = "/api/auth/admin/invite/"
ACCEPT = "/api/auth/admin/accept-invite/"
LOGIN = "/api/auth/login/"
PASSWORD = "Sunshine2026"
NEW = "Rainfall2027"
BODY = {"email": "New.Admin@Example.com", "full_name": "Neo Admin"}


def client_for(user):
    client = APIClient()
    response = client.post(LOGIN, {"email": user.email, "password": PASSWORD}, format="json")
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
    return client


@pytest.fixture
def boss():
    return User.objects.create_superuser("boss@example.com", "Big Boss", PASSWORD)


@pytest.fixture
def invite(boss, django_capture_on_commit_callbacks):
    """Invites BODY and returns (response, raw token from the email)."""
    client = client_for(boss)
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(INVITE, BODY, format="json")
    token = None
    if mail.outbox:
        token = re.search(r"token=([\w\-]+)", mail.outbox[-1].body).group(1)
    return response, token


def accept(token, password=NEW, confirm=None):
    body = {"token": token, "password": password, "password_confirm": confirm or password}
    return APIClient().post(ACCEPT, body, format="json")


#                      Inviting 


def test_super_admin_invites_an_admin(invite):
    response, token = invite
    assert response.status_code == 201
    data = response.json()["user"]
    assert data["email"] == "new.admin@example.com" and data["role"] == "admin"
    assert data["is_active"] is False and data["status"] == "active"
    user = User.objects.get(email="new.admin@example.com")
    assert user.is_staff and not user.is_superuser and not user.has_usable_password()
    assert user.profile  # created by the signal
    assert len(mail.outbox) == 1 and "Big Boss" in mail.outbox[0].body
    assert "accept-invite?token=" in mail.outbox[0].body and token


def test_only_the_super_admin_may_invite():
    anon = APIClient()
    assert anon.post(INVITE, BODY, format="json").status_code == 401
    plain = User.objects.create_user(
        "u@example.com", "Plain User", PASSWORD, is_email_verified=True
    )
    assert client_for(plain).post(INVITE, BODY, format="json").status_code == 403
    admin = User.objects.create_user(
        "a@example.com", "Some Admin", PASSWORD, role="admin", is_staff=True, is_email_verified=True
    )
    assert client_for(admin).post(INVITE, BODY, format="json").status_code == 403
    assert not User.objects.filter(email="new.admin@example.com").exists()
    assert len(mail.outbox) == 0


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"email": "not-an-email", "full_name": "Neo Admin"},
        {"email": "x@example.com", "full_name": "N"},
        {"email": "x@example.com", "full_name": "Neo 123"},
    ],
)
def test_invalid_invitations_are_refused(boss, body):
    assert client_for(boss).post(INVITE, body, format="json").status_code == 400
    assert User.objects.count() == 1


def test_an_existing_account_cannot_be_invited(boss):
    User.objects.create_user("new.admin@example.com", "Neo Admin", PASSWORD)
    response = client_for(boss).post(INVITE, BODY, format="json")
    assert response.status_code == 400 and response.json()["code"] == "account_exists"
    assert User.objects.get(email="new.admin@example.com").role == "user"


def test_a_working_admin_cannot_be_invited_again(invite, boss):
    _, token = invite
    assert accept(token).status_code == 200
    response = client_for(boss).post(INVITE, BODY, format="json")
    assert response.status_code == 400 and response.json()["code"] == "account_exists"


def test_inviting_again_sends_a_new_link_and_cancels_the_old_one(
    invite, boss, django_capture_on_commit_callbacks
):
    _, first = invite
    with django_capture_on_commit_callbacks(execute=True):
        again = client_for(boss).post(INVITE, BODY, format="json")
    assert again.status_code == 200 and User.objects.filter(role="admin").count() == 1
    second = re.search(r"token=([\w\-]+)", mail.outbox[-1].body).group(1)
    assert first != second
    assert accept(first).status_code == 400  # the old link no longer works
    assert accept(second).status_code == 200


def test_the_invitation_email_failing_keeps_the_account(boss, monkeypatch):
    from apps.accounts import tasks

    def broken(*args, **kwargs):
        raise ConnectionError("queue is down")

    monkeypatch.setattr(tasks.send_admin_invite_email, "delay", broken)
    response = client_for(boss).post(INVITE, BODY, format="json")
    assert response.status_code == 201 and User.objects.filter(role="admin").exists()


def test_invitations_are_limited_to_twenty_an_hour(boss):
    client = client_for(boss)
    codes = [
        client.post(INVITE, {"email": f"a{n}@example.com", "full_name": "Neo Admin"}).status_code
        for n in range(21)
    ]
    assert codes[:20] == [201] * 20 and codes[20] == 429


#                      Accepting 


def test_accepting_activates_the_admin_who_can_then_sign_in(invite):
    _, token = invite
    response = accept(token)
    assert response.status_code == 200
    user = User.objects.get(email="new.admin@example.com")
    assert user.is_active and user.is_email_verified and user.check_password(NEW)
    assert user.role == "admin" and user.is_staff and not user.is_superuser
    signed_in = APIClient().post(LOGIN, {"email": user.email, "password": NEW}, format="json")
    assert signed_in.status_code == 200 and signed_in.json()["user"]["role"] == "admin"
    assert SignInLog.objects.filter(event="invite_accepted", user=user).count() == 1


def test_an_admin_cannot_sign_in_before_accepting(invite):
    response = APIClient().post(
        LOGIN, {"email": "new.admin@example.com", "password": NEW}, format="json"
    )
    assert response.status_code == 401


def test_the_invitation_works_only_once(invite):
    _, token = invite
    assert accept(token).status_code == 200
    again = accept(token, password="Another2028")
    assert again.status_code == 400 and again.json()["code"] == "invalid_token"
    user = User.objects.get(email="new.admin@example.com")
    assert user.check_password(NEW)


def test_an_expired_invitation_is_refused(invite):
    _, token = invite
    AdminInviteToken.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
    assert accept(token).json()["code"] == "invalid_token"
    assert not User.objects.get(email="new.admin@example.com").is_active


@pytest.mark.parametrize("token", ["", "nonsense", "a" * 43])
def test_bad_invitation_links_are_refused(invite, token):
    assert accept(token).status_code == 400
    assert not User.objects.get(email="new.admin@example.com").is_active


@pytest.mark.parametrize(
    ("password", "confirm"),
    [("Short1", "Short1"), ("onlyletters", "onlyletters"), (NEW, "Different2027")],
)
def test_a_bad_password_leaves_the_invitation_usable(invite, password, confirm):
    _, token = invite
    assert accept(token, password, confirm).status_code == 400
    assert not User.objects.get(email="new.admin@example.com").is_active
    assert accept(token).status_code == 200  # the same link still works


def test_an_invitation_for_a_disabled_account_is_refused(invite):
    _, token = invite
    User.objects.filter(email="new.admin@example.com").update(status="suspended")
    assert accept(token).status_code == 400
    assert not User.objects.get(email="new.admin@example.com").is_active


def test_the_invitation_link_does_not_reset_a_working_password(invite, boss):
    """An invitation token cannot be used on an account that is already active."""
    _, token = invite
    User.objects.filter(email="new.admin@example.com").update(is_active=True)
    user = User.objects.get(email="new.admin@example.com")
    user.set_password(PASSWORD)
    user.save()
    assert accept(token).status_code == 400
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


def test_a_verification_or_reset_token_cannot_accept_an_invitation(invite):
    from apps.accounts import tokens

    admin = User.objects.get(email="new.admin@example.com")
    assert accept(tokens.create_reset_token(admin)).status_code == 400
    assert accept(tokens.create_verification_token(admin)).status_code == 400
    assert not User.objects.get(email="new.admin@example.com").is_active