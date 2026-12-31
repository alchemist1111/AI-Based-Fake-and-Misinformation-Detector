import csv
import io
from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import SignInLog, User

pytestmark = pytest.mark.django_db

LOG = "/api/admin/audit-log/"
EXPORT = "/api/admin/audit-log/export/"
LOGIN = "/api/auth/login/"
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


def add(
    days_ago=0,
    success=True,
    method="password",
    event="sign_in",
    reason=None,
    user=None,
    actor=None,
    email=None,
    detail="",
    ip="203.0.113.7",
    agent="TestBrowser/1.0",
):
    entry = SignInLog.objects.create(
        user=user,
        actor=actor,
        email_attempted=email or (user.email if user else "nobody@example.com"),
        method=method,
        event=event,
        success=success,
        failure_reason=reason,
        detail=detail,
        ip_address=ip,
        user_agent=agent,
    )
    moved = timezone.now() - timedelta(days=days_ago, hours=1 if days_ago else 0)
    SignInLog.objects.filter(pk=entry.pk).update(created_at=moved)
    return entry


@pytest.fixture
def boss():
    return User.objects.create_superuser("boss@example.com", "Big Boss", PASSWORD)


@pytest.fixture
def admin():
    return make("admin@example.com", "admin", full_name="Ada Admin")


@pytest.fixture
def plain():
    return make("user@example.com", full_name="Pat User")


def rows(response):
    assert response.status_code == 200, response.content
    return response.json()["results"]


def emails(response):
    return [r["email_attempted"] for r in rows(response)]


#  Who may see it 


@pytest.mark.parametrize("url", [LOG, EXPORT])
def test_admins_and_the_super_admin_can_open_it(admin, boss, url):
    assert client_for(admin).get(url).status_code == 200
    assert client_for(boss).get(url).status_code == 200


@pytest.mark.parametrize("url", [LOG, EXPORT])
def test_an_ordinary_user_is_refused_and_it_is_recorded(plain, url):
    assert client_for(plain).get(url).status_code == 403
    assert SignInLog.objects.filter(event="access_denied", user=plain).count() == 1


@pytest.mark.parametrize("url", [LOG, EXPORT])
def test_someone_who_is_not_signed_in_gets_401(url):
    assert APIClient().get(url).status_code == 401


def test_the_log_is_read_only(admin):
    client = client_for(admin)
    for method in (client.post, client.put, client.patch, client.delete):
        assert method(LOG, {}, format="json").status_code == 405


#  What each role sees 


def test_admins_do_not_see_addresses_or_browser_details(admin, plain):
    add(user=plain)
    entry = rows(client_for(admin).get(LOG))[0]
    assert "ip_address" not in entry and "user_agent" not in entry
    assert "203.0.113.7" not in client_for(admin).get(LOG).content.decode()


def test_the_super_admin_sees_addresses_and_browser_details(boss, plain):
    add(user=plain)
    entry = next(r for r in rows(client_for(boss).get(LOG)) if r["ip_address"] == "203.0.113.7")
    assert entry["user"]["email"] == "user@example.com"
    assert entry["ip_address"] == "203.0.113.7" and entry["user_agent"] == "TestBrowser/1.0"


def test_an_entry_names_the_account_and_who_acted(admin, plain):
    add(user=plain, actor=admin, event="status_changed", detail="active -> suspended")
    entry = next(r for r in rows(client_for(admin).get(LOG)) if r["event"] == "status_changed")
    assert entry["event_label"] == "Account status changed"
    assert entry["user"]["email"] == "user@example.com" and entry["user"]["full_name"] == "Pat User"
    assert entry["actor"]["email"] == "admin@example.com"
    assert entry["detail"] == "active -> suspended"
    assert set(entry["user"]) == {"id", "email", "full_name"}  # nothing else about the person


def test_an_attempt_without_an_account_has_no_user(admin):
    add(success=False, reason="unknown_email", email="stranger@example.com")
    entry = next(r for r in rows(client_for(admin).get(LOG)) if not r["success"])
    assert entry["user"] is None and entry["actor"] is None
    assert entry["email_attempted"] == "stranger@example.com"


#  Paging and order 


def test_the_log_is_newest_first_and_25_per_page(admin):
    for n in range(30):
        add(email=f"p{n:02d}@example.com", days_ago=n % 6)
    client = client_for(admin)
    first = client.get(LOG).json()
    assert len(first["results"]) == 25 and first["count"] >= 30
    dates = [r["created_at"] for r in first["results"]]
    assert dates == sorted(dates, reverse=True)
    assert client.get(LOG, {"page": 2}).json()["results"]


def test_oldest_first_can_be_asked_for(admin):
    add(email="old@example.com", days_ago=5)
    add(email="new@example.com", days_ago=0)
    dates = [r["created_at"] for r in rows(client_for(admin).get(LOG, {"ordering": "created_at"}))]
    assert dates == sorted(dates)


@pytest.mark.parametrize("ordering", ["email_attempted", "-id", "user__password", "x"])
def test_other_orderings_are_refused(admin, ordering):
    assert client_for(admin).get(LOG, {"ordering": ordering}).status_code == 400


def test_pages_are_stable_when_times_are_equal(admin):
    moment = timezone.now()
    for n in range(40):
        entry = add(email=f"same{n:02d}@example.com")
        SignInLog.objects.filter(pk=entry.pk).update(created_at=moment)
    client = client_for(admin)
    one = [r["id"] for r in client.get(LOG, {"search": "same"}).json()["results"]]
    two = [r["id"] for r in client.get(LOG, {"search": "same", "page": 2}).json()["results"]]
    assert len(set(one + two)) == 40


#  Filters 


def test_search_matches_the_attempted_address_the_account_and_the_actor(admin, plain):
    add(email="findme@example.com", success=False, reason="unknown_email")
    add(user=plain)
    add(user=plain, actor=make("actor@example.com", "admin", full_name="Zed Acting"))
    client = client_for(admin)
    assert emails(client.get(LOG, {"search": "findme"})) == ["findme@example.com"]
    assert len(rows(client.get(LOG, {"search": "Pat User"}))) == 2
    assert len(rows(client.get(LOG, {"search": "actor@example"}))) == 1


def test_filter_by_event_method_and_outcome(admin, plain):
    add(user=plain, event="password_changed", success=True)
    add(user=plain, method="google")
    add(success=False, reason="wrong_password")
    client = client_for(admin)
    assert {r["event"] for r in rows(client.get(LOG, {"event": "password_changed"}))} == {
        "password_changed"
    }
    assert all(r["method"] == "google" for r in rows(client.get(LOG, {"method": "google"})))
    failed = rows(client.get(LOG, {"success": "false"}))
    assert failed and not any(r["success"] for r in failed)
    ok = rows(client.get(LOG, {"success": "true"}))
    assert ok and all(r["success"] for r in ok)


def test_filter_by_reason(admin):
    add(success=False, reason="locked")
    add(success=False, reason="wrong_password")
    found = rows(client_for(admin).get(LOG, {"reason": "locked"}))
    assert [r["failure_reason"] for r in found] == ["locked"]


def test_filter_by_user(admin, plain):
    other = make("other@example.com")
    add(user=plain)
    add(user=other)
    found = rows(client_for(admin).get(LOG, {"user": str(plain.id)}))
    assert found and all(r["user"]["id"] == str(plain.id) for r in found)


def test_dates_include_the_whole_last_day(admin):
    today = timezone.localdate()
    add(email="dated1@example.com", days_ago=3)
    add(email="dated2@example.com", days_ago=1)
    add(email="dated3@example.com", days_ago=0)
    client = client_for(admin)
    start = (today - timedelta(days=1)).isoformat()
    assert set(emails(client.get(LOG, {"date_from": start, "search": "dated"}))) == {
        "dated2@example.com",
        "dated3@example.com",
    }
    end = (today - timedelta(days=1)).isoformat()
    assert set(emails(client.get(LOG, {"date_to": end, "search": "dated"}))) == {
        "dated1@example.com",
        "dated2@example.com",
    }
    day = today.isoformat()
    assert emails(client.get(LOG, {"date_from": day, "date_to": day, "search": "dated"})) == [
        "dated3@example.com"
    ]


def test_filters_combine(admin, plain):
    add(user=plain, success=False, reason="wrong_password", days_ago=0)
    add(user=plain, success=False, reason="wrong_password", days_ago=10)
    add(user=plain, success=True)
    found = rows(
        client_for(admin).get(
            LOG,
            {
                "user": str(plain.id),
                "success": "false",
                "date_from": (timezone.localdate() - timedelta(days=2)).isoformat(),
            },
        )
    )
    assert len(found) == 1


@pytest.mark.parametrize(
    "params",
    [
        {"event": "nonsense"},
        {"method": "carrier-pigeon"},
        {"success": "maybe"},
        {"user": "not-a-uuid"},
        {"date_from": "yesterday"},
        {"date_from": "2026-12-31", "date_to": "2026-12-01"},
        {"reason": "x" * 31},
    ],
)
def test_bad_filters_are_a_400_not_ignored(admin, params):
    assert client_for(admin).get(LOG, params).status_code == 400


def test_only_the_super_admin_can_filter_by_address(admin, boss, plain):
    add(user=plain, ip="198.51.100.9")
    add(user=plain, ip="203.0.113.7")
    assert client_for(admin).get(LOG, {"ip": "198.51.100.9"}).status_code == 400
    found = rows(client_for(boss).get(LOG, {"ip": "198.51.100.9"}))
    assert [r["ip_address"] for r in found] == ["198.51.100.9"]
    assert client_for(boss).get(LOG, {"ip": "999.1.1.1"}).status_code == 400


def test_search_text_is_not_run_as_a_query(admin):
    add(email="a@example.com")
    assert rows(client_for(admin).get(LOG, {"search": "' OR 1=1 --"})) == []
    assert rows(client_for(admin).get(LOG, {"search": "%"})) == []


#  Cost 


def test_the_number_of_queries_does_not_grow_with_the_data(
    admin, plain, django_assert_max_num_queries
):
    client = client_for(admin)
    for n in range(25):
        add(user=plain, actor=admin, email=f"q{n}@example.com")
    with django_assert_max_num_queries(6):
        assert client.get(LOG).status_code == 200


#  CSV export 


def parse(response):
    assert response.status_code == 200, response.content
    body = b"".join(response.streaming_content).decode()
    return list(csv.reader(io.StringIO(body)))


def test_the_export_is_a_csv_download(admin, plain):
    add(user=plain)
    response = client_for(admin).get(EXPORT)
    assert response["Content-Type"].startswith("text/csv")
    assert response["Content-Disposition"].startswith('attachment; filename="audit-log-')
    assert response["Content-Disposition"].endswith('.csv"')
    assert response["Cache-Control"] == "no-store"


def test_the_export_has_a_header_and_one_row_per_entry(admin, plain):
    add(user=plain, event="status_changed", detail="active -> suspended", actor=admin)
    table = parse(client_for(admin).get(EXPORT, {"event": "status_changed"}))
    assert table[0] == [
        "time",
        "event",
        "method",
        "outcome",
        "reason",
        "account",
        "email_attempted",
        "actor",
        "detail",
    ]
    assert len(table) == 2
    row = dict(zip(table[0], table[1], strict=True))
    assert row["event"] == "status_changed" and row["outcome"] == "success"
    assert row["account"] == "user@example.com" and row["actor"] == "admin@example.com"
    assert row["detail"] == "active -> suspended"
    assert row["time"][:4].isdigit() and "+03:00" in row["time"]  # local time with its offset


def test_the_export_follows_the_same_filters(admin, plain):
    add(user=plain, success=False, reason="wrong_password")
    add(user=plain, success=True)
    table = parse(client_for(admin).get(EXPORT, {"success": "false", "user": str(plain.id)}))
    assert len(table) == 2 and table[1][3] == "failed" and table[1][4] == "wrong_password"


def test_bad_filters_stop_the_export_too(admin):
    assert client_for(admin).get(EXPORT, {"event": "nonsense"}).status_code == 400


def test_admins_get_no_address_columns_and_the_super_admin_does(admin, boss, plain):
    add(user=plain)
    admin_text = b"".join(client_for(admin).get(EXPORT).streaming_content).decode()
    assert "ip_address" not in admin_text and "203.0.113.7" not in admin_text
    table = parse(client_for(boss).get(EXPORT))
    assert table[0][-2:] == ["ip_address", "user_agent"]
    assert any(row[-2:] == ["203.0.113.7", "TestBrowser/1.0"] for row in table[1:])


@pytest.mark.parametrize("text", ["=1+1", "+cmd", "-2+3", "@SUM(A1)", "\tx", "\rx"])
def test_cells_that_look_like_formulas_are_defused(admin, text):
    add(email="evil@example.com", detail=text, agent=text)
    table = parse(client_for(admin).get(EXPORT, {"search": "evil"}))
    assert table[1][-1] == "'" + text  # the detail column is last for administrators


def test_commas_quotes_and_line_breaks_stay_in_their_cell(admin):
    add(email="odd@example.com", detail='a, "b"\nc')
    table = parse(client_for(admin).get(EXPORT, {"search": "odd"}))
    assert len(table) == 2 and table[1][-1] == 'a, "b"\nc'


def test_every_export_is_recorded_in_the_log(admin, plain):
    add(user=plain)
    response = client_for(admin).get(EXPORT)
    parse(response)
    entry = SignInLog.objects.get(event="audit_exported")
    assert entry.user == admin and entry.success
    assert entry.detail == response["X-Row-Count"] + " rows"


def test_the_export_stops_at_the_limit(admin, monkeypatch):
    monkeypatch.setattr("apps.adminpanel.views.EXPORT_LIMIT", 5)
    for n in range(12):
        add(email=f"lim{n}@example.com")
    response = client_for(admin).get(EXPORT, {"search": "lim"})
    table = parse(response)
    assert len(table) == 6 and response["X-Row-Count"] == "5"


def test_exports_are_rate_limited(admin):
    client = client_for(admin)
    for _ in range(10):
        assert client.get(EXPORT).status_code == 200
    assert client.get(EXPORT).status_code == 429
    assert client.get(LOG).status_code == 200  # reading the log on screen is not limited