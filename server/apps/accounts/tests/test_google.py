import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts import tokens
from apps.accounts.google import GoogleNotConfigured, GoogleTokenError, verify_google_id_token
from apps.accounts.models import SignInLog, User

pytestmark = pytest.mark.django_db

GOOGLE = "/api/auth/google/"
REFRESH = "/api/auth/refresh/"
CLAIMS = {
    "sub": "1234567890",
    "email": "Jane@Example.com",
    "email_verified": True,
    "name": "Jane Doe",
}


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def as_google(monkeypatch):
    """Makes the token check return the given claims, or raise."""

    def use(claims=None, error=None):
        def fake(token):
            if error:
                raise error
            return {**CLAIMS, **(claims or {})}

        monkeypatch.setattr("apps.accounts.services.verify_google_id_token", fake)

    return use


def post(api, accept_terms=True, credential="a-google-token"):
    return api.post(GOOGLE, {"credential": credential, "accept_terms": accept_terms}, format="json")


def test_new_google_user_gets_a_verified_account(api, as_google):
    as_google()
    response = post(api)
    assert response.status_code == 200 and response.json()["access"]
    assert "refresh_token" in response.cookies
    user = User.objects.get(email="jane@example.com")
    assert user.role == "user" and user.is_email_verified and user.google_subject == "1234567890"
    assert user.full_name == "Jane Doe" and user.privacy_accepted_at
    assert not user.has_usable_password() and user.profile
    entry = SignInLog.objects.get()
    assert entry.method == "google" and entry.success and entry.user == user


def test_a_new_account_needs_the_terms_accepted(api, as_google):
    as_google()
    response = post(api, accept_terms=False)
    assert response.status_code == 400 and response.json()["code"] == "terms_not_accepted"
    assert not User.objects.exists()
    assert SignInLog.objects.get().failure_reason == "terms_not_accepted"


def test_a_known_google_user_signs_in_without_the_terms(api, as_google):
    as_google()
    post(api)
    assert post(api, accept_terms=False).status_code == 200
    assert User.objects.count() == 1


def test_the_same_google_account_signs_in_after_its_email_changed(api, as_google):
    as_google()
    post(api)
    as_google({"email": "new.address@example.com"})
    assert post(api, accept_terms=False).status_code == 200
    assert User.objects.count() == 1


def test_a_verified_password_account_is_linked_and_keeps_its_password(api, as_google):
    user = User.objects.create_user(
        "jane@example.com", "Jane Doe", "Sunshine2026", is_email_verified=True
    )
    as_google()
    assert post(api, accept_terms=False).status_code == 200
    user.refresh_from_db()
    assert user.google_subject == "1234567890" and user.check_password("Sunshine2026")
    assert User.objects.count() == 1


def test_linking_an_unverified_account_removes_the_unproven_password(api, as_google):
    user = User.objects.create_user("jane@example.com", "Jane Doe", "Sunshine2026")
    old_refresh = tokens.issue_login_tokens(user)["refresh"]
    as_google()
    assert post(api, accept_terms=False).status_code == 200
    user.refresh_from_db()
    assert user.is_email_verified and not user.has_usable_password()
    other = APIClient()
    other.cookies["refresh_token"] = old_refresh
    assert other.post(REFRESH).status_code == 401  # the earlier session is over


def test_an_email_google_did_not_verify_is_refused(api, as_google):
    as_google({"email_verified": False})
    response = post(api)
    assert response.status_code == 403 and response.json()["code"] == "google_email_not_verified"
    assert not User.objects.exists()


def test_an_email_linked_to_another_google_account_is_refused(api, as_google):
    User.objects.create_user(
        "jane@example.com",
        "Jane Doe",
        None,
        is_email_verified=True,
        google_subject="other-subject",
    )
    as_google()
    response = post(api)
    assert response.status_code == 403 and response.json()["code"] == "google_account_mismatch"


@pytest.mark.parametrize(
    "state", [{"status": "suspended"}, {"status": "deleted"}, {"is_active": False}]
)
def test_deactivated_accounts_are_refused_and_not_linked(api, as_google, state):
    user = User.objects.create_user("jane@example.com", "Jane Doe", "Sunshine2026", **state)
    as_google()
    response = post(api)
    assert response.status_code == 403 and response.json()["code"] == "account_deactivated"
    user.refresh_from_db()
    assert user.google_subject is None


def test_an_invited_admin_cannot_skip_the_invitation(api, as_google):
    admin = User.objects.create_pending_admin("jane@example.com", "Jane Doe")
    as_google()
    response = post(api)
    assert response.status_code == 403 and response.json()["code"] == "invite_pending"
    admin.refresh_from_db()
    assert not admin.is_active and admin.google_subject is None


def test_an_invalid_token_is_refused_and_logged(api, as_google):
    as_google(error=GoogleTokenError("expired"))
    response = post(api)
    assert response.status_code == 401 and response.json()["code"] == "google_sign_in_failed"
    entry = SignInLog.objects.get()
    assert entry.method == "google" and not entry.success and entry.failure_reason == "invalid_token"


def test_google_sign_in_reports_when_it_is_not_configured(api, as_google):
    as_google(error=GoogleNotConfigured())
    assert post(api).status_code == 503


def test_the_token_check_needs_a_client_id():
    with override_settings(GOOGLE_OAUTH_CLIENT_ID=""), pytest.raises(GoogleNotConfigured):
        verify_google_id_token("x")


def test_the_token_check_turns_google_library_errors_into_ours(monkeypatch):
    def refuse(token, request, audience):
        raise ValueError("Wrong number of segments in token")

    monkeypatch.setattr("apps.accounts.google.id_token.verify_oauth2_token", refuse)
    with override_settings(GOOGLE_OAUTH_CLIENT_ID="id.apps.googleusercontent.com"):
        with pytest.raises(GoogleTokenError):
            verify_google_id_token("not-a-jwt")


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("José O'Brien-Smith", "José O'Brien-Smith"),
        ("J4ne 007", "Jane"),
        (None, "Jane"),
        ("", "Jane"),
    ],
)
def test_the_name_falls_back_to_the_email_when_google_gives_a_bad_one(
    api, as_google, name, expected
):
    as_google({"name": name})
    post(api)
    assert User.objects.get().full_name == expected


def test_a_missing_credential_is_a_validation_error(api):
    assert api.post(GOOGLE, {}, format="json").status_code == 400


def test_google_attempts_share_the_login_rate_limit(api, as_google):
    as_google(error=GoogleTokenError("bad"))
    codes = [post(api).status_code for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429