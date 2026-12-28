import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts import tokens
from apps.accounts.google import GoogleNotConfigured, GoogleTokenError, verify_google_id_token
from apps.accounts.models import SignInLog, User

pytestmark = pytest.mark.django_db

GOOGLE = "/api/auth/google/"
REFRESH = "/api/auth/refresh/"
NONCE = "/api/auth/google/nonce/"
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
def as_google(monkeypatch, api):
    """Makes the token check return the given claims, or raise.
        - The nonce in the claims is the one the nonce endpoint last gave this browser.
    """

    def use(claims=None, error=None):
        def fake(token):
            if error:
                raise error
            nonce = api.cookies["google_nonce"].value if "google_nonce" in api.cookies else None
            return {**CLAIMS, "nonce": nonce, **(claims or {})}

        monkeypatch.setattr("apps.accounts.services.verify_google_id_token", fake)

    return use


def post(api, accept_terms=True, credential="a-google-token", fresh_nonce=True):
    if fresh_nonce:
        api.post(NONCE)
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


#                     Nonce tests


def test_the_nonce_endpoint_gives_a_nonce_and_sets_a_cookie(api):
    response = api.post(NONCE)
    nonce = response.json()["nonce"]
    assert len(nonce) >= 40
    cookie = response.cookies["google_nonce"]
    assert cookie.value == nonce and cookie["httponly"] and cookie["path"] == "/api/auth/google/"
    assert api.post(NONCE).json()["nonce"] != nonce


def test_a_token_without_a_nonce_is_refused(api, as_google):
    as_google({"nonce": None})
    response = post(api)
    assert response.status_code == 401 and not User.objects.exists()
    assert SignInLog.objects.get().failure_reason == "invalid_nonce"


def test_a_token_with_a_nonce_we_never_issued_is_refused(api, as_google):
    as_google({"nonce": "made-up-by-someone"})
    api.cookies["google_nonce"] = "made-up-by-someone"
    response = post(api, fresh_nonce=False)
    assert response.status_code == 401 and not User.objects.exists()


def test_a_token_whose_nonce_differs_from_the_cookie_is_refused(api, as_google):
    other_browser_nonce = APIClient().post(NONCE).json()["nonce"]
    as_google({"nonce": other_browser_nonce})
    assert post(api).status_code == 401  # this browser's cookie has a different nonce


def test_a_missing_nonce_cookie_is_refused(api, as_google):
    as_google({"nonce": APIClient().post(NONCE).json()["nonce"]})
    assert post(api, fresh_nonce=False).status_code == 401


def test_a_nonce_works_only_once(api, as_google):
    as_google()
    first = post(api)
    assert first.status_code == 200
    replay = APIClient()
    replay.cookies["google_nonce"] = api.cookies["google_nonce"].value
    # the stolen token and its nonce, replayed from another client
    nonce = api.cookies["google_nonce"].value
    as_google({"nonce": nonce})
    replay_response = replay.post(GOOGLE, {"credential": "x", "accept_terms": True}, format="json")
    assert replay_response.status_code == 401


def test_an_expired_nonce_is_refused(api, as_google):
    from django.core.cache import cache

    as_google()
    api.post(NONCE)
    cache.clear()  # the nonce has expired
    assert post(api, fresh_nonce=False).status_code == 401


def test_the_terms_step_can_reuse_the_same_token(api, as_google):
    as_google()
    first = post(api, accept_terms=False)
    assert first.json()["code"] == "terms_not_accepted"
    second = post(api, accept_terms=True, fresh_nonce=False)  # same nonce, same token
    assert second.status_code == 200 and User.objects.count() == 1


def test_a_successful_sign_in_clears_the_nonce_cookie(api, as_google):
    as_google()
    response = post(api)
    assert response.cookies["google_nonce"].value == ""


#                  Profile picture tests

PICTURE = "https://lh3.googleusercontent.com/a/photo=s96-c"


def test_the_google_picture_link_is_stored_and_shown(api, as_google):
    as_google({"picture": PICTURE})
    response = post(api)
    assert User.objects.get().profile.picture_url == PICTURE
    assert response.json()["user"]["profile"]["picture_url"] == PICTURE


def test_the_picture_link_is_refreshed_on_each_google_sign_in(api, as_google):
    as_google({"picture": PICTURE})
    post(api)
    new = "https://lh3.googleusercontent.com/a/other=s96-c"
    as_google({"picture": new})
    post(api, accept_terms=False)
    assert User.objects.get().profile.picture_url == new


def test_a_missing_picture_keeps_the_old_one(api, as_google):
    as_google({"picture": PICTURE})
    post(api)
    as_google({"picture": None})
    post(api, accept_terms=False)
    assert User.objects.get().profile.picture_url == PICTURE


@pytest.mark.parametrize(
    "link",
    [
        "http://lh3.googleusercontent.com/a/photo",
        "https://evil.example.com/photo.png",
        "https://googleusercontent.com.evil.example/photo",
        "javascript:alert(1)",
        "https://lh3.googleusercontent.com/" + "a" * 600,
    ],
)
def test_other_picture_links_are_not_stored(api, as_google, link):
    as_google({"picture": link})
    assert post(api).status_code == 200
    assert User.objects.get().profile.picture_url == ""


def test_a_linked_password_account_also_gets_the_picture(api, as_google):
    User.objects.create_user("jane@example.com", "Jane Doe", "Sunshine2026", is_email_verified=True)
    as_google({"picture": PICTURE})
    post(api, accept_terms=False)
    assert User.objects.get().profile.picture_url == PICTURE