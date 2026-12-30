from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.accounts.models import SignInLog, User

pytestmark = pytest.mark.django_db

LOGIN = "/api/auth/login/"
REFRESH = "/api/auth/refresh/"
LOGOUT = "/api/auth/logout/"
ME = "/api/auth/me/"
PASSWORD = "Sunshine2026"


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def user():
    return User.objects.create_user(
        "jane@example.com", "Jane Doe", PASSWORD, is_email_verified=True
    )


def login(api, email="jane@example.com", password=PASSWORD):
    return api.post(LOGIN, {"email": email, "password": password}, format="json")


# Signing in tests


def test_successful_login(api, user):
    response = login(api, email="Jane@EXAMPLE.com")  # case does not matter
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == "jane@example.com" and "refresh" not in body
    assert AccessToken(body["access"])["role"] == "user"
    cookie = response.cookies["refresh_token"]
    assert cookie["httponly"] and cookie["samesite"] == "Strict" and cookie["path"] == "/api/auth/"
    assert cookie["max-age"] == 30 * 60
    user.refresh_from_db()
    assert user.last_login is not None
    entry = SignInLog.objects.get()
    assert entry.success and entry.user == user and entry.method == "password"
    assert entry.ip_address == "127.0.0.1" and entry.failure_reason is None


def test_admin_session_is_shorter(api):
    User.objects.create_superuser("root@example.com", "Root Admin", PASSWORD)
    response = login(api, email="root@example.com")
    assert response.cookies["refresh_token"]["max-age"] == 15 * 60
    assert AccessToken(response.json()["access"])["role"] == "super_admin"


def test_wrong_password_and_unknown_email_look_the_same(api, user):
    wrong = login(api, password="Wrong-Passw0rd")
    unknown = login(api, email="nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.json()["code"] == "invalid_credentials" and "refresh_token" not in wrong.cookies


def test_every_attempt_is_logged_without_the_password(api, user):
    login(api, password="Wrong-Passw0rd")
    login(api, email="nobody@example.com", password="Another1Secret")
    login(api)
    reasons = list(
        SignInLog.objects.order_by("created_at").values_list("failure_reason", flat=True)
    )
    assert reasons == ["wrong_password", "unknown_email", None]
    nobody = SignInLog.objects.get(failure_reason="unknown_email")
    assert nobody.user is None and nobody.email_attempted == "nobody@example.com"
    for entry in SignInLog.objects.all():
        text = " ".join(str(value) for value in vars(entry).values())
        assert "Wrong-Passw0rd" not in text and "Another1Secret" not in text
        assert PASSWORD not in text


def test_unverified_account_is_refused_with_a_hint(api):
    User.objects.create_user("new@example.com", "New User", PASSWORD)
    response = login(api, email="new@example.com")
    assert response.status_code == 403 and response.json()["code"] == "email_not_verified"
    # without the right password nothing is revealed
    assert login(api, email="new@example.com", password="Wrong-Passw0rd").status_code == 401


@pytest.mark.parametrize("status", ["suspended", "deleted"])
def test_deactivated_account_is_refused(api, user, status):
    User.objects.filter(pk=user.pk).update(status=status)
    response = login(api)
    assert response.status_code == 403 and response.json()["code"] == "account_deactivated"
    assert SignInLog.objects.get().failure_reason == "deactivated"


def test_google_only_account_cannot_sign_in_with_a_password(api):
    google = User.objects.create_user("g@example.com", "Google User", None, is_email_verified=True)
    assert not google.has_usable_password()
    assert login(api, email="g@example.com", password="Anything123").status_code == 401


def test_login_needs_both_fields(api):
    assert api.post(LOGIN, {"email": "jane@example.com"}, format="json").status_code == 400
    assert api.post(LOGIN, {}, format="json").status_code == 400


# Lock rule tests


def test_five_wrong_passwords_lock_the_account_for_fifteen_minutes(api, user):
    codes = [login(api, password="Wrong-Passw0rd").status_code for _ in range(5)]
    assert codes == [401, 401, 401, 401, 429]
    user.refresh_from_db()
    assert user.is_locked
    assert timedelta(minutes=14) < user.locked_until - timezone.now() <= timedelta(minutes=15)
    assert SignInLog.objects.filter(failure_reason="locked_out").count() == 1
    # even the right password is refused while locked
    response = login(api)
    assert response.status_code == 429 and response.json()["code"] == "account_locked"
    assert SignInLog.objects.filter(failure_reason="locked").count() == 1


def test_account_can_sign_in_again_after_the_lock_ends(api, user):
    for _ in range(5):
        login(api, password="Wrong-Passw0rd")
    User.objects.filter(pk=user.pk).update(locked_until=timezone.now() - timedelta(seconds=1))
    assert login(api).status_code == 200


def test_a_successful_sign_in_resets_the_failure_count(api, user):
    for _ in range(4):
        login(api, password="Wrong-Passw0rd")
    assert login(api).status_code == 200
    user.refresh_from_db()
    assert user.failed_login_count == 0
    for _ in range(4):  # four more failures are still not enough to lock
        login(api, password="Wrong-Passw0rd")
    assert login(api).status_code == 200


def test_login_is_limited_to_ten_per_minute_from_one_address(api, user):
    codes = [login(api, email=f"x{n}@example.com").status_code for n in range(10)]
    assert set(codes) == {401}
    assert login(api).status_code == 429


# The signed-in user tests


def test_me_needs_a_token_and_returns_the_user(api, user):
    assert api.get(ME).status_code == 401
    access = login(api).json()["access"]
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    response = client.get(ME)
    assert response.status_code == 200 and response.json()["email"] == "jane@example.com"
    assert "password" not in response.json()
    assert response.json()["has_password"] is True


def test_me_says_when_the_account_has_no_password(api, user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {login(api).json()['access']}")
    user.set_unusable_password()
    user.save(update_fields=["password"])
    assert client.get(ME).json()["has_password"] is False


def test_me_can_change_only_the_name(api, user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {login(api).json()['access']}")
    response = client.patch(ME, {"full_name": "Jane  Q Doe", "role": "admin"}, format="json")
    assert response.status_code == 200 and response.json()["full_name"] == "Jane Q Doe"
    user.refresh_from_db()
    assert user.role == "user"
    assert client.patch(ME, {"full_name": "X"}, format="json").status_code == 400


def test_access_token_stops_working_when_the_account_is_suspended(api, user):
    access = login(api).json()["access"]
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    assert client.get(ME).status_code == 200
    User.objects.filter(pk=user.pk).update(status="suspended")
    assert client.get(ME).status_code == 401


# Refresh and sign-out tests


def test_refresh_rotates_the_token(api, user):
    login(api)
    old = api.cookies["refresh_token"].value
    response = api.post(REFRESH)
    assert response.status_code == 200 and "access" in response.json()
    new = api.cookies["refresh_token"].value
    assert new != old
    other = APIClient()  # the old token is revoked, so replaying it fails
    other.cookies["refresh_token"] = old
    assert other.post(REFRESH).status_code == 401


def test_refresh_without_a_cookie_or_with_a_bad_one(api):
    assert api.post(REFRESH).json()["code"] == "no_session"
    api.cookies["refresh_token"] = "garbage"
    response = api.post(REFRESH)
    assert response.status_code == 401 and response.json()["code"] == "session_ended"


def test_refresh_is_refused_for_a_suspended_account_and_ends_its_sessions(api, user):
    login(api)
    second = APIClient()
    login(second)
    User.objects.filter(pk=user.pk).update(status="suspended")
    assert api.post(REFRESH).status_code == 401
    assert second.post(REFRESH).status_code == 401  # every session of the account is revoked


def test_an_access_token_is_not_accepted_as_a_refresh_token(api, user):
    access = login(api).json()["access"]
    other = APIClient()
    other.cookies["refresh_token"] = access
    assert other.post(REFRESH).status_code == 401


def test_logout_revokes_the_refresh_token_and_clears_the_cookie(api, user):
    login(api)
    refresh = api.cookies["refresh_token"].value
    response = api.post(LOGOUT)
    assert response.status_code == 204
    assert response.cookies["refresh_token"]["max-age"] == 0
    other = APIClient()
    other.cookies["refresh_token"] = refresh
    assert other.post(REFRESH).status_code == 401
    assert APIClient().post(LOGOUT).status_code == 204  # signing out twice is fine


def test_refresh_token_in_a_cookie_has_the_right_claims(api, user):
    login(api)
    token = RefreshToken(api.cookies["refresh_token"].value)
    assert token["user_id"] == str(user.id) and token["role"] == "user"