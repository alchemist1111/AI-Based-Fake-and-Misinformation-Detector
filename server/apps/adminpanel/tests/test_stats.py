from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import SignInLog, User

pytestmark = pytest.mark.django_db

STATS = "/api/admin/stats/"
LOGIN = "/api/auth/login/"
PASSWORD = "Sunshine2026"


def make(email, role="user", **extra):
    return User.objects.create_user(
        email,
        extra.pop("full_name", "Some Person"),
        PASSWORD,
        role=role,
        is_staff=role != "user",
        is_email_verified=extra.pop("is_email_verified", True),
        **extra,
    )


def client_for(user):
    client = APIClient()
    response = client.post(LOGIN, {"email": user.email, "password": PASSWORD}, format="json")
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
    return client


def get(client, **params):
    return client.get(STATS, params)


def log(days_ago=0, success=True, method="password", reason=None, user=None, event="sign_in"):
    entry = SignInLog.objects.create(
        user=user,
        email_attempted=user.email if user else "nobody@example.com",
        method=method,
        event=event,
        success=success,
        failure_reason=reason,
    )
    # created_at is set by the model, so it is moved back afterwards
    moved = timezone.now() - timedelta(days=days_ago, hours=1 if days_ago else 0)
    SignInLog.objects.filter(pk=entry.pk).update(created_at=moved)
    return entry


def age(user, days):
    User.objects.filter(pk=user.pk).update(created_at=timezone.now() - timedelta(days=days))


@pytest.fixture
def boss():
    return User.objects.create_superuser("boss@example.com", "Big Boss", PASSWORD)


@pytest.fixture
def admin():
    return make("admin@example.com", "admin", full_name="Ada Admin")


@pytest.fixture
def plain():
    return make("user@example.com", full_name="Pat User")


#  Who may see it 


def test_admins_and_the_super_admin_can_see_the_figures(admin, boss):
    assert get(client_for(admin)).status_code == 200
    assert get(client_for(boss)).status_code == 200


def test_an_ordinary_user_is_refused_and_it_is_recorded(plain):
    response = get(client_for(plain))
    assert response.status_code == 403
    entry = SignInLog.objects.get(event="access_denied")
    assert entry.user == plain and entry.detail == f"GET {STATS}"


def test_someone_who_is_not_signed_in_gets_401():
    assert APIClient().get(STATS).status_code == 401


def test_only_reading_is_allowed(admin):
    client = client_for(admin)
    assert client.post(STATS, {}, format="json").status_code == 405
    assert client.delete(STATS).status_code == 405


#  The period 


def test_the_default_period_is_30_days_ending_today(admin):
    body = get(client_for(admin)).json()
    assert body["period_days"] == 30
    dates = [row["date"] for row in body["registrations"]]
    assert len(dates) == 30 and dates == sorted(dates)
    assert dates[-1] == timezone.localdate().isoformat()
    assert [row["date"] for row in body["sign_ins"]] == dates


@pytest.mark.parametrize("days", [7, 30, 90])
def test_the_allowed_periods(admin, days):
    body = get(client_for(admin), days=days).json()
    assert body["period_days"] == days and len(body["registrations"]) == days


@pytest.mark.parametrize("days", ["15", "0", "-7", "abc", "7.5"])
def test_other_periods_are_refused(admin, days):
    assert get(client_for(admin), days=days).status_code == 400


def test_a_blank_period_means_the_default(admin):
    assert get(client_for(admin), days="").json()["period_days"] == 30


def test_days_without_activity_are_listed_with_zeros(admin):
    body = get(client_for(admin), days=7).json()
    assert all(row["successful"] >= 0 and row["failed"] == 0 for row in body["sign_ins"])
    assert sum(row["count"] for row in body["registrations"]) == 1  # the admin's own account


#  User figures 


def test_users_are_counted_by_role_status_and_verification(admin, boss, plain):
    make("two@example.com", is_email_verified=False)
    suspended = make("three@example.com")
    suspended.status = "suspended"
    suspended.save()
    users = get(client_for(admin)).json()["users"]
    assert users["total"] == 5
    assert users["by_role"] == {"user": 3, "admin": 1, "super_admin": 1}
    assert users["by_status"] == {"active": 4, "suspended": 1, "deleted": 0}
    assert users["verified"] == 4 and users["unverified"] == 1


def test_every_role_and_status_is_present_even_when_zero(admin):
    users = get(client_for(admin)).json()["users"]
    assert set(users["by_role"]) == {"user", "admin", "super_admin"}
    assert set(users["by_status"]) == {"active", "suspended", "deleted"}


def test_locked_accounts_are_counted_only_while_locked(admin):
    locked = make("locked@example.com")
    locked.locked_until = timezone.now() + timedelta(minutes=10)
    locked.save()
    expired = make("expired@example.com")
    expired.locked_until = timezone.now() - timedelta(minutes=1)
    expired.save()
    assert get(client_for(admin)).json()["users"]["locked_now"] == 1


def test_invited_admins_who_have_not_accepted_are_pending(admin):
    invited = User.objects.create_user("invited@example.com", "Ivy Invited", None, role="admin")
    invited.is_active = False
    invited.save()
    suspended_invite = User.objects.create_user("off@example.com", "Off Admin", None, role="admin")
    suspended_invite.is_active = False
    suspended_invite.status = "suspended"
    suspended_invite.save()
    assert get(client_for(admin)).json()["users"]["pending_invites"] == 1


def test_new_accounts_in_the_period_ignore_older_ones(admin):
    old = make("old@example.com")
    age(old, 40)
    recent = make("recent@example.com")
    age(recent, 3)
    assert get(client_for(admin), days=30).json()["users"]["new_in_period"] == 2  # admin, recent
    assert get(client_for(admin), days=90).json()["users"]["new_in_period"] == 3


def test_registrations_are_counted_on_the_day_they_happened(admin):
    for n in range(2):
        age(make(f"a{n}@example.com"), 2)
    age(make("b@example.com"), 5)
    rows = {r["date"]: r["count"] for r in get(client_for(admin), days=7).json()["registrations"]}
    two_days = (timezone.localdate() - timedelta(days=2)).isoformat()
    five_days = (timezone.localdate() - timedelta(days=5)).isoformat()
    assert rows[two_days] == 2 and rows[five_days] == 1
    assert rows[timezone.localdate().isoformat()] == 1  # the admin


#  Sign-in figures 


def test_sign_ins_are_split_into_successful_and_failed_per_day(admin, plain):
    client = client_for(admin)
    log(0, True, user=plain)
    log(2, True, user=plain)
    log(2, False, reason="wrong_password", user=plain)
    log(2, False, reason="unknown_email")
    rows = {r["date"]: r for r in get(client, days=7).json()["sign_ins"]}
    two_days = (timezone.localdate() - timedelta(days=2)).isoformat()
    assert rows[two_days]["successful"] == 1 and rows[two_days]["failed"] == 2
    today = rows[timezone.localdate().isoformat()]
    assert today["successful"] == 2 and today["failed"] == 0  # the admin's own, and one more


def test_only_sign_in_attempts_count_not_other_events(admin, plain):
    client = client_for(admin)
    before = get(client).json()["sign_ins"][-1]
    log(0, True, user=plain, event="password_changed")
    log(0, False, reason="role_not_allowed", user=plain, event="access_denied")
    log(0, True, user=plain, event="status_changed")
    assert get(client).json()["sign_ins"][-1] == before


def test_activity_before_the_period_is_left_out(admin, plain):
    client = client_for(admin)
    log(20, True, user=plain)
    log(20, False, reason="wrong_password", user=plain)
    seven = get(client, days=7).json()
    thirty = get(client, days=30).json()
    assert sum(r["failed"] for r in seven["sign_ins"]) == 0
    assert sum(r["failed"] for r in thirty["sign_ins"]) == 1
    assert seven["failure_reasons"] == []


def test_sign_in_methods_count_successful_sign_ins_only(admin, plain):
    client = client_for(admin)
    log(0, True, "google", user=plain)
    log(1, True, "google", user=plain)
    log(1, False, "google", reason="invalid_nonce")
    methods = get(client).json()["sign_in_methods"]
    assert methods == {"password": 1, "google": 2}  # the admin signed in with a password once


def test_people_who_signed_in_are_counted_once_each(admin, plain):
    client = client_for(admin)
    for days_ago in (0, 1, 2):
        log(days_ago, True, user=plain)
    log(0, False, reason="wrong_password", user=make("other@example.com"))
    assert get(client).json()["users"]["signed_in_in_period"] == 2  # the admin and Pat


def test_failure_reasons_are_ranked_and_limited_to_five(admin):
    client = client_for(admin)
    reasons = {
        "wrong_password": 4,
        "unknown_email": 3,
        "locked": 2,
        "unverified": 2,
        "deactivated": 1,
        "invalid_nonce": 1,
    }
    for reason, times in reasons.items():
        for _ in range(times):
            log(0, False, reason=reason)
    rows = get(client).json()["failure_reasons"]
    assert len(rows) == 5
    assert rows[0] == {"reason": "wrong_password", "count": 4}
    assert [r["count"] for r in rows] == [4, 3, 2, 2, 1]
    assert rows[2]["reason"] == "locked" and rows[3]["reason"] == "unverified"  # ties by name


def test_failures_without_a_reason_are_not_listed(admin):
    log(0, False, reason=None)
    assert get(client_for(admin)).json()["failure_reasons"] == []


#  Shape and cost 


def test_the_response_has_exactly_the_documented_fields(admin):
    body = get(client_for(admin)).json()
    assert set(body) == {
        "generated_at",
        "period_days",
        "users",
        "registrations",
        "sign_ins",
        "sign_in_methods",
        "failure_reasons",
    }
    assert set(body["users"]) == {
        "total",
        "verified",
        "unverified",
        "locked_now",
        "pending_invites",
        "new_in_period",
        "signed_in_in_period",
        "by_role",
        "by_status",
    }


def test_no_personal_details_are_in_the_response(admin, plain):
    log(0, False, reason="wrong_password", user=plain)
    text = get(client_for(admin)).content.decode()
    assert "user@example.com" not in text and "Pat User" not in text


def test_the_number_of_queries_does_not_grow_with_the_data(admin, django_assert_max_num_queries):
    client = client_for(admin)
    for n in range(15):
        log(
            n % 5, bool(n % 2), reason=None if n % 2 else "wrong_password", user=make(f"u{n}@x.com")
        )
    with django_assert_max_num_queries(14):
        get(client, days=90)