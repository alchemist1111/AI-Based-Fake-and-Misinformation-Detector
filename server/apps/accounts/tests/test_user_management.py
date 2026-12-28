import pytest
from rest_framework.response import Response
from rest_framework.test import APIClient, APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from apps.accounts.models import SignInLog, User
from apps.accounts.permissions import IsAdminRole, IsSuperAdmin, IsVerified

pytestmark = pytest.mark.django_db

LIST = "/api/auth/users/"
LOGIN = "/api/auth/login/"
REFRESH = "/api/auth/refresh/"
ME = "/api/auth/me/"
PASSWORD = "Sunshine2026"


def make(email, role="user", **extra):
    staff = role != "user"
    return User.objects.create_user(
        email,
        extra.pop("full_name", "Some Person"),
        PASSWORD,
        role=role,
        is_staff=staff,
        is_email_verified=extra.pop("is_email_verified", True),
        **extra,
    )


def client_for(user):
    client = APIClient()
    response = client.post(LOGIN, {"email": user.email, "password": PASSWORD}, format="json")
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
    return client


@pytest.fixture
def boss():
    return User.objects.create_superuser("boss@example.com", "Big Boss", PASSWORD)


@pytest.fixture
def admin():
    return make("admin@example.com", "admin", full_name="Ada Admin")


@pytest.fixture
def plain():
    return make("user@example.com", full_name="Pat User")


def status_url(user):
    return f"{LIST}{user.id}/status/"


#                 Roles Tests


def test_admins_and_the_super_admin_can_list_users(admin, boss, plain):
    assert client_for(admin).get(LIST).status_code == 200
    assert client_for(boss).get(LIST).status_code == 200


def test_ordinary_users_are_refused_and_recorded(plain):
    response = client_for(plain).get(LIST)
    assert response.status_code == 403
    entry = SignInLog.objects.get(event="access_denied")
    assert entry.user == plain and not entry.success
    assert entry.failure_reason == "role_not_allowed" and entry.detail == "GET /api/auth/users/"


def test_anonymous_requests_get_401_and_are_not_recorded():
    assert APIClient().get(LIST).status_code == 401
    assert not SignInLog.objects.filter(event="access_denied").exists()


def test_a_deactivated_admin_is_refused(admin):
    client = client_for(admin)
    User.objects.filter(pk=admin.pk).update(status="suspended", is_active=False)
    assert client.get(LIST).status_code == 401


def _check(permission, user):
    class Probe(APIView):
        permission_classes = [permission]

        def get(self, request):
            return Response("ok")

    request = APIRequestFactory().get("/probe/")
    force_authenticate(request, user=user)
    return Probe.as_view()(request).status_code


def test_role_permissions(admin, boss, plain):
    assert [_check(IsSuperAdmin, u) for u in (boss, admin, plain)] == [200, 403, 403]
    assert [_check(IsAdminRole, u) for u in (boss, admin, plain)] == [200, 200, 403]


def test_unverified_users_cannot_pass_the_verified_check():
    unverified = make("new@example.com", is_email_verified=False)
    verified = make("old@example.com")
    assert _check(IsVerified, verified) == 200
    assert _check(IsVerified, unverified) == 403
    entry = SignInLog.objects.get(event="access_denied")
    assert entry.user == unverified and entry.failure_reason == "email_not_verified"


#                  List, pagination, search, filters Tests


@pytest.fixture
def many(boss):
    return [make(f"person{n:02d}@example.com", full_name="Person Number") for n in range(45)]


def test_the_list_has_20_per_page(admin, many):
    client = client_for(admin)
    first = client.get(LIST).json()
    assert first["count"] == 47  # 45 people, the admin and the super admin
    assert len(first["results"]) == 20 and first["next"] and first["previous"] is None
    second = client.get(LIST, {"page": 2}).json()
    third = client.get(LIST, {"page": 3}).json()
    assert len(second["results"]) == 20 and len(third["results"]) == 7
    ids = [u["id"] for page in (first, second, third) for u in page["results"]]
    assert len(set(ids)) == 47  # no user twice, none missing
    assert client.get(LIST, {"page": 4}).status_code == 404


def test_the_page_size_cannot_be_changed(admin, many):
    assert len(client_for(admin).get(LIST, {"page_size": 100}).json()["results"]) == 20


def test_the_list_shows_account_state_and_no_secrets(admin, plain):
    row = next(u for u in client_for(admin).get(LIST).json()["results"] if u["id"] == str(plain.id))
    assert row["status"] == "active" and row["is_active"] is True
    assert row["is_pending_invite"] is False and row["has_google"] is False
    assert not {"password", "google_subject", "failed_login_count"} & set(row)


def test_search_by_name_or_email(admin, plain):
    client = client_for(admin)
    assert [u["email"] for u in client.get(LIST, {"search": "pat us"}).json()["results"]] == [
        "user@example.com"
    ]
    assert client.get(LIST, {"search": "ADMIN@exam"}).json()["count"] == 1
    assert client.get(LIST, {"search": "nobody-here"}).json()["count"] == 0


def test_filters(admin, boss, plain):
    make("unverified@example.com", is_email_verified=False)
    User.objects.create_pending_admin("invited@example.com", "In Vited")
    make("gone@example.com", status="suspended", is_active=False)
    client = client_for(admin)
    emails = lambda **q: {u["email"] for u in client.get(LIST, q).json()["results"]}  # noqa: E731
    assert emails(role="admin") == {"admin@example.com", "invited@example.com"}
    assert emails(role="super_admin") == {"boss@example.com"}
    assert emails(status="suspended") == {"gone@example.com"}
    assert emails(is_email_verified="false") == {"unverified@example.com", "invited@example.com"}
    assert emails(role="admin", is_email_verified="false") == {"invited@example.com"}
    invited = next(u for u in client.get(LIST, {"search": "invited"}).json()["results"])
    assert invited["is_pending_invite"] is True


def test_ordering(admin, plain):
    client = client_for(admin)
    by_email = [u["email"] for u in client.get(LIST, {"ordering": "email"}).json()["results"]]
    assert by_email == sorted(by_email)
    newest_first = client.get(LIST).json()["results"]
    assert newest_first[0]["email"] == "user@example.com"  # created last


@pytest.mark.parametrize(
    "query",
    [
        {"role": "king"},
        {"status": "dead"},
        {"ordering": "password"},
        {"is_email_verified": "maybe"},
    ],
)
def test_bad_query_values_are_a_400(admin, query):
    assert client_for(admin).get(LIST, query).status_code == 400


def test_one_user(admin, plain):
    client = client_for(admin)
    assert client.get(f"{LIST}{plain.id}/").json()["email"] == "user@example.com"
    assert client.get(f"{LIST}00000000-0000-0000-0000-000000000000/").status_code == 404
    assert client_for(plain).get(f"{LIST}{plain.id}/").status_code == 403


#                   Suspending, deleting, restoring Tests


def test_admin_suspends_a_user_and_ends_their_sessions(admin, plain):
    user_client = client_for(plain)
    cookie_client = APIClient()
    cookie_client.post(LOGIN, {"email": plain.email, "password": PASSWORD}, format="json")
    assert user_client.get(ME).status_code == 200

    response = client_for(admin).post(status_url(plain), {"status": "suspended"}, format="json")
    assert response.status_code == 200
    assert response.json()["status"] == "suspended" and response.json()["is_active"] is False
    assert user_client.get(ME).status_code == 401  # the access token stops working at once
    assert cookie_client.post(REFRESH).status_code == 401  # and so does the refresh cookie
    assert (
        APIClient()
        .post(LOGIN, {"email": plain.email, "password": PASSWORD}, format="json")
        .json()["code"]
        == "account_deactivated"
    )


def test_the_change_is_recorded_with_who_did_it(admin, plain):
    client_for(admin).post(status_url(plain), {"status": "suspended"}, format="json")
    entry = SignInLog.objects.get(event="status_changed")
    assert entry.user == plain and entry.actor == admin and entry.detail == "active -> suspended"


def test_restoring_an_account_lets_the_user_sign_in_again(admin, plain):
    client = client_for(admin)
    client.post(status_url(plain), {"status": "deleted"}, format="json")
    restored = client.post(status_url(plain), {"status": "active"}, format="json")
    assert restored.json()["is_active"] is True
    assert (
        APIClient().post(LOGIN, {"email": plain.email, "password": PASSWORD}, format="json")
    ).status_code == 200


def test_an_invited_admin_stays_switched_off_when_restored(boss):
    pending = User.objects.create_pending_admin("invited@example.com", "In Vited")
    client = client_for(boss)
    client.post(status_url(pending), {"status": "deleted"}, format="json")  # cancels the invite
    restored = client.post(status_url(pending), {"status": "active"}, format="json").json()
    assert restored["is_active"] is False and restored["is_pending_invite"] is True


def test_a_google_only_user_is_switched_on_again_when_restored(admin):
    google = User.objects.create_user(
        "g@example.com", "Google User", None, is_email_verified=True, google_subject="sub-1"
    )
    client = client_for(admin)
    client.post(status_url(google), {"status": "suspended"}, format="json")
    assert client.post(status_url(google), {"status": "active"}, format="json").json()["is_active"]


def test_only_the_super_admin_can_manage_admins(admin, boss):
    other = make("other.admin@example.com", "admin")
    refused = client_for(admin).post(status_url(other), {"status": "suspended"}, format="json")
    assert refused.status_code == 403 and refused.json()["code"] == "not_allowed"
    other.refresh_from_db()
    assert other.status == "active"
    assert (
        SignInLog.objects.filter(event="access_denied", failure_reason="not_allowed").count() == 1
    )
    allowed = client_for(boss).post(status_url(other), {"status": "suspended"}, format="json")
    assert allowed.status_code == 200


def test_nobody_can_change_the_super_admin(admin, boss):
    for actor in (admin, boss):
        response = client_for(actor).post(status_url(boss), {"status": "suspended"}, format="json")
        assert response.status_code == 403
    boss.refresh_from_db()
    assert boss.status == "active"


def test_nobody_can_change_their_own_account(admin, boss):
    for actor in (admin, boss):
        response = client_for(actor).post(status_url(actor), {"status": "deleted"}, format="json")
        assert response.status_code == 403 and response.json()["code"] == "cannot_manage_self"


def test_ordinary_users_cannot_change_status(plain):
    other = make("other@example.com")
    assert (
        client_for(plain).post(status_url(other), {"status": "deleted"}, format="json").status_code
        == 403
    )
    other.refresh_from_db()
    assert other.status == "active"


def test_a_bad_status_or_unknown_user(admin, plain):
    client = client_for(admin)
    assert client.post(status_url(plain), {"status": "banished"}, format="json").status_code == 400
    assert client.post(status_url(plain), {}, format="json").status_code == 400
    missing = f"{LIST}00000000-0000-0000-0000-000000000000/status/"
    assert client.post(missing, {"status": "suspended"}, format="json").status_code == 404