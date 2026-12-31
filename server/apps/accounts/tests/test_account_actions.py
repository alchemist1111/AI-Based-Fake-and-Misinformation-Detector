import re

import pytest
from django.core import mail
from rest_framework.test import APIClient

from apps.accounts.models import AdminInviteToken, SignInLog, User

pytestmark = pytest.mark.django_db

LIST = "/api/auth/users/"
LOGIN = "/api/auth/login/"
REFRESH = "/api/auth/refresh/"
INVITE = "/api/auth/admin/invite/"
ACCEPT = "/api/auth/admin/accept-invite/"
PASSWORD = "Sunshine2026"


def make(email, role="user", **extra):
    return User.objects.create_user(
        email,
        extra.pop("full_name", "Some Person"),
        PASSWORD,
        role=role,
        is_staff=role != "user",
        is_email_verified=True,
        **extra,
    )


def client_for(user):
    client = APIClient()
    response = client.post(LOGIN, {"email": user.email, "password": PASSWORD}, format="json")
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
    return client


def url(user, action):
    return f"{LIST}{user.id}/{action}/"


@pytest.fixture
def boss():
    return User.objects.create_superuser("boss@example.com", "Big Boss", PASSWORD)


@pytest.fixture
def admin():
    return make("admin@example.com", "admin", full_name="Ada Admin")


@pytest.fixture
def plain():
    return make("user@example.com", full_name="Pat User")


def lock(user):
    for _ in range(5):
        APIClient().post(LOGIN, {"email": user.email, "password": "wrong-Password1"}, format="json")
    user.refresh_from_db()
    assert user.is_locked


ACTIONS = ["unlock", "end-sessions", "resend-invite"]


#  Rules shared by all three actions 


@pytest.mark.parametrize("action", ACTIONS)
def test_someone_who_is_not_signed_in_gets_401(plain, action):
    assert APIClient().post(url(plain, action)).status_code == 401


@pytest.mark.parametrize("action", ACTIONS)
def test_an_ordinary_user_is_refused_and_it_is_recorded(plain, action):
    other = make("other@example.com")
    assert client_for(plain).post(url(other, action)).status_code == 403
    assert SignInLog.objects.filter(event="access_denied", user=plain).count() == 1


@pytest.mark.parametrize("action", ACTIONS)
def test_only_post_is_allowed(boss, plain, action):
    client = client_for(boss)
    assert client.get(url(plain, action)).status_code == 405
    assert client.delete(url(plain, action)).status_code == 405


@pytest.mark.parametrize("action", ["unlock", "end-sessions"])
def test_an_unknown_account_is_a_404(boss, action):
    missing = f"{LIST}00000000-0000-4000-8000-000000000000/{action}/"
    assert client_for(boss).post(missing).status_code == 404


@pytest.mark.parametrize("action", ["unlock", "end-sessions"])
def test_nobody_acts_on_their_own_account_or_the_super_admin(boss, admin, action):
    admin_client = client_for(admin)
    assert admin_client.post(url(admin, action)).json()["code"] == "cannot_manage_self"
    assert admin_client.post(url(boss, action)).json()["code"] == "not_allowed"
    assert client_for(boss).post(url(boss, action)).status_code == 403


@pytest.mark.parametrize("action", ["unlock", "end-sessions"])
def test_an_admin_cannot_act_on_another_admin_but_the_super_admin_can(boss, admin, action):
    other = make("other.admin@example.com", "admin")
    other.failed_login_count = 2
    other.save()
    response = client_for(admin).post(url(other, action))
    assert response.status_code == 403 and response.json()["code"] == "not_allowed"
    assert SignInLog.objects.filter(event="access_denied", user=admin).count() == 1
    assert client_for(boss).post(url(other, action)).status_code == 200


#  Unlock 


def test_an_admin_unlocks_a_locked_user_who_can_then_sign_in(admin, plain):
    lock(plain)
    blocked = APIClient().post(LOGIN, {"email": plain.email, "password": PASSWORD}, format="json")
    assert blocked.status_code == 429
    response = client_for(admin).post(url(plain, "unlock"))
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "user@example.com can sign in again."
    assert body["user"]["locked_until"] is None and body["user"]["email"] == plain.email
    plain.refresh_from_db()
    assert plain.failed_login_count == 0 and plain.locked_until is None
    ok = APIClient().post(LOGIN, {"email": plain.email, "password": PASSWORD}, format="json")
    assert ok.status_code == 200


def test_unlocking_is_recorded_with_who_did_it(admin, plain):
    lock(plain)
    client_for(admin).post(url(plain, "unlock"))
    entry = SignInLog.objects.get(event="account_unlocked")
    assert entry.user == plain and entry.actor == admin and entry.success


def test_an_account_with_failed_attempts_but_no_lock_can_be_reset(admin, plain):
    plain.failed_login_count = 3
    plain.save()
    assert client_for(admin).post(url(plain, "unlock")).status_code == 200
    plain.refresh_from_db()
    assert plain.failed_login_count == 0


def test_an_account_that_is_not_locked_is_a_400_and_not_recorded(admin, plain):
    response = client_for(admin).post(url(plain, "unlock"))
    assert response.status_code == 400 and response.json()["code"] == "not_locked"
    assert not SignInLog.objects.filter(event="account_unlocked").exists()


#  End sessions 


def two_sessions(user):
    refresh = []
    for _ in range(2):
        client = APIClient()
        client.post(LOGIN, {"email": user.email, "password": PASSWORD}, format="json")
        refresh.append(client.cookies["refresh_token"].value)
    return refresh


def can_refresh(token):
    client = APIClient()
    client.cookies["refresh_token"] = token
    return client.post(REFRESH).status_code == 200


def test_every_session_of_the_account_is_ended(admin, plain):
    first, second = two_sessions(plain)
    assert can_refresh(first)
    response = client_for(admin).post(url(plain, "end-sessions"))
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "user@example.com has been signed out everywhere."
    assert body["sessions_ended"] == 2 and body["user"]["email"] == plain.email
    assert not can_refresh(second)


def test_the_person_can_sign_in_again_afterwards(admin, plain):
    client_for(admin).post(url(plain, "end-sessions"))
    ok = APIClient().post(LOGIN, {"email": plain.email, "password": PASSWORD}, format="json")
    assert ok.status_code == 200


def test_other_accounts_keep_their_sessions(admin, plain):
    other = make("other@example.com")
    (other_token,) = two_sessions(other)[:1]
    client_for(admin).post(url(plain, "end-sessions"))
    assert can_refresh(other_token)


def test_ending_sessions_is_recorded_and_can_be_repeated(admin, plain):
    two_sessions(plain)
    client = client_for(admin)
    client.post(url(plain, "end-sessions"))
    again = client.post(url(plain, "end-sessions"))
    assert again.status_code == 200 and again.json()["sessions_ended"] == 0
    entries = SignInLog.objects.filter(event="sessions_ended").order_by("created_at")
    assert [e.detail for e in entries] == ["2 sessions", "0 sessions"]
    assert all(e.user == plain and e.actor == admin for e in entries)


def test_one_session_is_spelt_in_the_singular(admin, plain):
    APIClient().post(LOGIN, {"email": plain.email, "password": PASSWORD}, format="json")
    client_for(admin).post(url(plain, "end-sessions"))
    assert SignInLog.objects.get(event="sessions_ended", user=plain).detail == "1 session"


def test_a_suspended_account_can_have_its_sessions_ended_too(admin, plain):
    plain.status = "suspended"
    plain.save()
    assert client_for(admin).post(url(plain, "end-sessions")).status_code == 200


#  Resend invitation 


@pytest.fixture
def invited(boss, django_capture_on_commit_callbacks):
    """An admin who has been invited and has not accepted. Returns (user, first token)."""
    with django_capture_on_commit_callbacks(execute=True):
        client_for(boss).post(
            INVITE, {"email": "new.admin@example.com", "full_name": "Neo Admin"}, format="json"
        )
    token = re.search(r"token=([\w\-]+)", mail.outbox[-1].body).group(1)
    mail.outbox.clear()
    return User.objects.get(email="new.admin@example.com"), token


def accept(token, password="Rainfall2027"):
    body = {"token": token, "password": password, "password_confirm": password}
    return APIClient().post(ACCEPT, body, format="json")


def test_the_super_admin_sends_a_new_invitation(boss, invited, django_capture_on_commit_callbacks):
    user, first = invited
    with django_capture_on_commit_callbacks(execute=True):
        response = client_for(boss).post(url(user, "resend-invite"))
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "A new invitation has been sent to new.admin@example.com."
    assert body["user"]["is_pending_invite"] is True
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["new.admin@example.com"]
    assert "Big Boss" in mail.outbox[0].body
    second = re.search(r"token=([\w\-]+)", mail.outbox[0].body).group(1)
    assert second != first


def test_the_old_link_stops_working_and_the_new_one_works(
    boss, invited, django_capture_on_commit_callbacks
):
    user, first = invited
    with django_capture_on_commit_callbacks(execute=True):
        client_for(boss).post(url(user, "resend-invite"))
    second = re.search(r"token=([\w\-]+)", mail.outbox[0].body).group(1)
    assert accept(first).status_code == 400
    assert accept(second).status_code == 200
    assert AdminInviteToken.objects.filter(user=user, used_at__isnull=True).count() == 0


def test_resending_is_recorded(boss, invited):
    user, _ = invited
    client_for(boss).post(url(user, "resend-invite"))
    entry = SignInLog.objects.get(event="invite_resent")
    assert entry.user == user and entry.actor == boss and entry.success


def test_an_admin_who_is_not_the_super_admin_cannot_resend(admin, invited):
    user, _ = invited
    response = client_for(admin).post(url(user, "resend-invite"))
    assert response.status_code == 403
    assert SignInLog.objects.filter(event="access_denied", user=admin).count() == 1


def test_only_pending_invitations_can_be_resent(boss, admin, plain, invited):
    user, token = invited
    client = client_for(boss)
    for target in (admin, plain):
        response = client.post(url(target, "resend-invite"))
        assert response.status_code == 400 and response.json()["code"] == "not_pending_invite"
    assert accept(token).status_code == 200  # after accepting, there is nothing to resend
    user.refresh_from_db()
    again = client.post(url(user, "resend-invite"))
    assert again.status_code == 400 and again.json()["code"] == "not_pending_invite"
    assert not SignInLog.objects.filter(event="invite_resent").exists()


def test_a_suspended_invitee_cannot_be_sent_an_invitation(boss, invited):
    user, _ = invited
    user.status = "suspended"
    user.save()
    response = client_for(boss).post(url(user, "resend-invite"))
    assert response.status_code == 400 and response.json()["code"] == "not_pending_invite"


def test_resending_shares_the_invitation_limit(boss, invited):
    user, _ = invited
    client = client_for(boss)
    # The first invitation (in the fixture) used one of the 20 an hour
    statuses = [client.post(url(user, "resend-invite")).status_code for _ in range(20)]
    assert statuses[:19] == [200] * 19 and statuses[19] == 429


#  Limits and shape 


def test_actions_are_limited_to_60_an_hour_per_administrator(admin, plain):
    client = client_for(admin)
    statuses = [client.post(url(plain, "end-sessions")).status_code for _ in range(61)]
    assert statuses[:60] == [200] * 60 and statuses[60] == 429


def test_the_answer_has_only_the_documented_fields(admin, plain):
    client = client_for(admin)
    ended = client.post(url(plain, "end-sessions")).json()
    assert set(ended) == {"message", "user", "sessions_ended"}
    plain.failed_login_count = 1
    plain.save()
    unlocked = client.post(url(plain, "unlock")).json()
    assert set(unlocked) == {"message", "user"}
    assert "'password'" not in str(unlocked) and "token" not in str(unlocked)