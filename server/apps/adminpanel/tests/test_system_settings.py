from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import tasks, tokens
from apps.accounts.models import SignInLog, User
from apps.common.models import SystemSettings

pytestmark = pytest.mark.django_db

URL = "/api/admin/settings/"
LOGIN = "/api/auth/login/"
PASSWORD = "Sunshine2026"
NAMES = list(SystemSettings.LIMITS)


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


@pytest.fixture
def boss():
    return User.objects.create_superuser("boss@example.com", "Big Boss", PASSWORD)


@pytest.fixture
def admin():
    return make("admin@example.com", "admin", full_name="Ada Admin")


@pytest.fixture
def plain():
    return make("user@example.com", full_name="Pat User")


def change(user, **values):
    return client_for(user).patch(URL, values, format="json")


def current():
    return SystemSettings.objects.get(pk=1)


#  Who can read and who can change


def test_someone_who_is_not_signed_in_gets_401():
    assert APIClient().get(URL).status_code == 401
    assert APIClient().patch(URL, {"login_max_failures": 4}, format="json").status_code == 401


def test_an_ordinary_user_is_refused_and_it_is_recorded(plain):
    assert client_for(plain).get(URL).status_code == 403
    assert client_for(plain).patch(URL, {"login_max_failures": 4}, format="json").status_code == 403
    assert SignInLog.objects.filter(event="access_denied", user=plain).count() == 2


def test_an_admin_can_read_the_settings(admin):
    response = client_for(admin).get(URL)
    assert response.status_code == 200
    assert response.json()["login_max_failures"] == 5


def test_an_admin_cannot_change_them_and_it_is_recorded(admin):
    response = change(admin, login_max_failures=3)
    assert response.status_code == 403
    assert SystemSettings.load().login_max_failures == 5
    denied = SignInLog.objects.get(event="access_denied", user=admin)
    assert denied.failure_reason == "role_not_allowed" and denied.detail == f"PATCH {URL}"


def test_only_get_and_patch_are_allowed(boss):
    client = client_for(boss)
    assert client.put(URL, {"login_max_failures": 4}, format="json").status_code == 405
    assert client.post(URL, {}, format="json").status_code == 405
    assert client.delete(URL).status_code == 405


#  What is shown 


def test_a_new_database_shows_the_factory_values(admin):
    assert SystemSettings.objects.count() == 0
    data = client_for(admin).get(URL).json()
    assert {name: data[name] for name in NAMES} == {
        "login_max_failures": 5,
        "login_lock_minutes": 15,
        "verification_link_hours": 24,
        "reset_link_minutes": 60,
        "invite_link_hours": 72,
        "session_minutes_user": 30,
        "session_minutes_admin": 15,
        "log_retention_days": 365,
    }
    assert data["updated_by"] is None
    assert SystemSettings.objects.count() == 1


def test_each_setting_comes_with_its_range_and_factory_value(admin):
    data = client_for(admin).get(URL).json()
    assert data["limits"]["login_max_failures"] == {"min": 3, "max": 10}
    assert data["limits"]["log_retention_days"] == {"min": 30, "max": 1825}
    assert set(data["limits"]) == set(NAMES) and data["defaults"]["invite_link_hours"] == 72


def test_the_answer_has_only_the_documented_fields(admin):
    data = client_for(admin).get(URL).json()
    assert set(data) == {*NAMES, "updated_at", "updated_by", "limits", "defaults"}


def test_reading_takes_a_fixed_number_of_queries(admin, django_assert_max_num_queries):
    client = client_for(admin)
    client.get(URL)
    with django_assert_max_num_queries(6):
        client.get(URL)


#  Changing 


def test_the_super_admin_changes_one_setting(boss):
    response = change(boss, login_max_failures=3)
    data = response.json()
    assert response.status_code == 200 and data["login_max_failures"] == 3
    assert data["changed"] == ["login_max_failures"] and data["message"] == "Settings saved."
    assert current().login_max_failures == 3 and current().login_lock_minutes == 15


def test_who_changed_it_and_when_is_kept(boss):
    data = change(boss, login_lock_minutes=30).json()
    assert data["updated_by"]["email"] == "boss@example.com"
    assert current().updated_by == boss


def test_several_settings_change_together(boss):
    data = change(boss, login_max_failures=4, invite_link_hours=48, log_retention_days=90).json()
    assert sorted(data["changed"]) == [
        "invite_link_hours",
        "log_retention_days",
        "login_max_failures",
    ]
    row = current()
    assert (row.login_max_failures, row.invite_link_hours, row.log_retention_days) == (4, 48, 90)


def test_a_change_is_recorded_with_the_old_and_new_value(boss):
    change(boss, login_max_failures=3, login_lock_minutes=30)
    entry = SignInLog.objects.get(event="settings_changed")
    assert entry.user == boss and entry.actor == boss and entry.success
    assert "login_max_failures 5 to 3" in entry.detail
    assert "login_lock_minutes 15 to 30" in entry.detail
    assert entry.ip_address and entry.user_agent is not None


def test_the_record_is_on_the_audit_log_for_administrators(boss, admin):
    change(boss, reset_link_minutes=30)
    rows = client_for(admin).get("/api/admin/audit-log/", {"event": "settings_changed"}).json()
    assert rows["count"] == 1 and rows["results"][0]["event_label"] == "System settings changed"
    assert "ip_address" not in rows["results"][0]


def test_the_same_value_is_not_a_change(boss):
    change(boss, login_max_failures=3)
    again = change(boss, login_max_failures=3).json()
    assert again["changed"] == [] and again["message"] == "Nothing was changed."
    assert SignInLog.objects.filter(event="settings_changed").count() == 1


def test_a_change_to_the_value_it_already_has_leaves_the_author_alone(boss):
    other = User.objects.create_superuser("second@example.com", "Second Boss", PASSWORD)
    change(boss, login_max_failures=3)
    change(other, login_max_failures=3)
    assert current().updated_by == boss


def test_only_the_settings_sent_are_changed(boss):
    change(boss, session_minutes_user=60)
    change(boss, session_minutes_admin=20)
    row = current()
    assert (row.session_minutes_user, row.session_minutes_admin) == (60, 20)


def test_settings_can_be_put_back_to_the_factory_values(boss):
    change(boss, login_max_failures=3, login_lock_minutes=30)
    defaults = client_for(boss).get(URL).json()["defaults"]
    assert change(boss, **defaults).status_code == 200
    assert current().login_max_failures == 5 and current().login_lock_minutes == 15


def test_changes_are_limited_to_60_an_hour(boss):
    client = client_for(boss)
    statuses = [
        client.patch(URL, {"login_max_failures": 4}, format="json").status_code for _ in range(61)
    ]
    assert statuses[:60] == [200] * 60 and statuses[60] == 429


def test_reading_does_not_use_up_the_limit_for_changes(boss):
    client = client_for(boss)
    for _ in range(70):
        assert client.get(URL).status_code == 200
    assert client.patch(URL, {"login_max_failures": 4}, format="json").status_code == 200


#  What is refused 


@pytest.mark.parametrize("name", NAMES)
def test_a_value_below_the_lowest_is_refused(boss, name):
    low, _ = SystemSettings.LIMITS[name]
    response = change(boss, **{name: low - 1})
    assert response.status_code == 400 and name in str(response.json())


@pytest.mark.parametrize("name", NAMES)
def test_a_value_above_the_highest_is_refused(boss, name):
    _, high = SystemSettings.LIMITS[name]
    response = change(boss, **{name: high + 1})
    assert response.status_code == 400 and name in str(response.json())


@pytest.mark.parametrize("name", NAMES)
def test_the_lowest_and_highest_values_are_accepted(boss, name):
    low, high = SystemSettings.LIMITS[name]
    if name == "session_minutes_admin":
        change(boss, session_minutes_user=high)  # the admins' time may not pass the users'
    if name == "session_minutes_user":
        change(boss, session_minutes_admin=low)
    assert change(boss, **{name: high}).status_code == 200
    assert change(boss, **{name: low}).status_code == 200


@pytest.mark.parametrize("bad", ["many", "", None, 3.5, [4], True])
def test_a_value_that_is_not_a_whole_number_is_refused(boss, bad):
    assert change(boss, login_max_failures=bad).status_code == 400
    assert current().login_max_failures == 5


def test_a_number_sent_as_text_is_understood(boss):
    assert change(boss, login_max_failures="4").status_code == 200
    assert current().login_max_failures == 4


def test_an_empty_request_is_refused(boss):
    assert change(boss).status_code == 400


def test_a_name_that_is_not_a_setting_is_refused(boss):
    response = change(boss, login_max_failures=4, colour="red")
    assert response.status_code == 400 and "colour" in str(response.json())
    assert current().login_max_failures == 5


@pytest.mark.parametrize("name", ["updated_at", "updated_by", "limits", "defaults", "id"])
def test_the_fields_that_are_only_shown_cannot_be_set(boss, name):
    assert change(boss, **{name: 1}).status_code == 400


def test_one_bad_value_means_nothing_is_saved_or_recorded(boss):
    response = change(boss, login_max_failures=4, login_lock_minutes=1)
    assert response.status_code == 400
    assert current().login_max_failures == 5
    assert SignInLog.objects.filter(event="settings_changed").count() == 0


def test_administrators_cannot_have_longer_sessions_than_users(boss):
    response = change(boss, session_minutes_admin=45)
    assert response.status_code == 400 and "session_minutes_admin" in str(response.json())
    assert current().session_minutes_admin == 15


def test_lowering_the_users_time_below_the_admins_is_refused(boss):
    response = change(boss, session_minutes_user=10)
    assert response.status_code == 400
    assert current().session_minutes_user == 30


def test_both_session_times_can_be_changed_together(boss):
    assert change(boss, session_minutes_user=10, session_minutes_admin=8).status_code == 200


#  The settings are really used


def wrong(email, times):
    return [
        APIClient().post(LOGIN, {"email": email, "password": "wrong-Password1"}, format="json")
        for _ in range(times)
    ]


def test_the_number_of_wrong_passwords_before_a_lock_follows_the_setting(boss, plain):
    change(boss, login_max_failures=3)
    assert [r.status_code for r in wrong(plain.email, 3)] == [401, 401, 429]
    plain.refresh_from_db()
    assert plain.is_locked


def test_with_a_higher_number_the_account_is_not_locked_so_soon(boss, plain):
    change(boss, login_max_failures=8)
    assert {r.status_code for r in wrong(plain.email, 7)} == {401}
    assert not User.objects.get(pk=plain.pk).is_locked


def test_the_length_of_the_lock_follows_the_setting(boss, plain):
    change(boss, login_max_failures=3, login_lock_minutes=45)
    wrong(plain.email, 3)
    plain.refresh_from_db()
    left = plain.locked_until - timezone.now()
    assert timedelta(minutes=44) < left <= timedelta(minutes=45)


def test_the_message_names_the_minutes_of_the_lock(boss, plain):
    change(boss, login_max_failures=3, login_lock_minutes=45)
    last = wrong(plain.email, 3)[-1]
    assert last.json()["detail"] == "Too many failed attempts. Please try again in 45 minutes."


def test_a_locked_person_is_told_how_long_is_left(boss, plain):
    change(boss, login_max_failures=3, login_lock_minutes=30)
    wrong(plain.email, 3)
    User.objects.filter(pk=plain.pk).update(locked_until=timezone.now() + timedelta(seconds=90))
    detail = APIClient().post(LOGIN, {"email": plain.email, "password": PASSWORD}, format="json")
    assert detail.status_code == 429 and "in 2 minutes" in detail.json()["detail"]


def test_the_last_minute_of_a_lock_is_spelt_in_the_singular(plain):
    User.objects.filter(pk=plain.pk).update(locked_until=timezone.now() + timedelta(seconds=20))
    response = APIClient().post(LOGIN, {"email": plain.email, "password": PASSWORD}, format="json")
    assert response.json()["detail"].endswith("in 1 minute.")


def test_link_lifetimes_follow_the_settings(boss, plain):
    change(boss, verification_link_hours=2, reset_link_minutes=15, invite_link_hours=5)
    from apps.accounts.models import AdminInviteToken, EmailVerificationToken, PasswordResetToken

    tokens.create_verification_token(plain)
    tokens.create_reset_token(plain)
    tokens.create_invite_token(plain)
    now = timezone.now()
    verify = EmailVerificationToken.objects.get(user=plain).expires_at - now
    reset = PasswordResetToken.objects.get(user=plain).expires_at - now
    invite = AdminInviteToken.objects.get(user=plain).expires_at - now
    assert timedelta(hours=1, minutes=59) < verify <= timedelta(hours=2)
    assert timedelta(minutes=14) < reset <= timedelta(minutes=15)
    assert timedelta(hours=4, minutes=59) < invite <= timedelta(hours=5)


def test_the_emails_state_the_lifetime_that_is_in_force(boss):
    change(boss, verification_link_hours=2, reset_link_minutes=15)
    unverified = make("new@example.com", is_email_verified=False)
    tasks.send_verification_email.apply(args=[str(unverified.id)])
    assert "expires in 2 hours" in mail.outbox[-1].body
    tasks.send_password_reset_email.apply(args=[str(unverified.id)])
    assert "expires in 15 minutes" in mail.outbox[-1].body


def test_the_invitation_email_states_the_lifetime_that_is_in_force(boss):
    change(boss, invite_link_hours=48)
    invited = User.objects.create_user(
        "new.admin@example.com", "New Admin", None, role="admin", is_active=False
    )
    tasks.send_admin_invite_email.apply(args=[str(invited.id), "Big Boss"])
    assert "expires in 48 hours" in mail.outbox[-1].body


def test_the_session_length_follows_the_setting_for_each_role(boss, admin, plain):
    change(boss, session_minutes_user=45, session_minutes_admin=10)
    for person, seconds in ((plain, 2700), (admin, 600), (boss, 600)):
        response = APIClient().post(
            LOGIN, {"email": person.email, "password": PASSWORD}, format="json"
        )
        assert response.cookies["refresh_token"]["max-age"] == seconds


def test_the_refresh_token_itself_expires_when_the_setting_says(boss, plain):
    from rest_framework_simplejwt.tokens import RefreshToken

    change(boss, session_minutes_user=45, session_minutes_admin=10)
    refresh = RefreshToken(tokens.issue_login_tokens(plain)["refresh"])
    left = refresh["exp"] - int(timezone.now().timestamp())
    assert 2690 <= left <= 2700


def test_old_log_rows_are_deleted_after_the_number_of_days_in_the_setting(boss, plain):
    change(boss, log_retention_days=30)
    old = SignInLog.objects.create(
        user=plain, email_attempted=plain.email, method="password", success=True
    )
    recent = SignInLog.objects.create(
        user=plain, email_attempted=plain.email, method="password", success=True
    )
    SignInLog.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=31))
    SignInLog.objects.filter(pk=recent.pk).update(created_at=timezone.now() - timedelta(days=29))
    tasks.purge_old_sign_in_logs()
    assert not SignInLog.objects.filter(pk=old.pk).exists()
    assert SignInLog.objects.filter(pk=recent.pk).exists()


def test_the_factory_values_apply_when_nothing_was_changed(plain):
    old = SignInLog.objects.create(
        user=plain, email_attempted=plain.email, method="password", success=True
    )
    SignInLog.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=364))
    tasks.purge_old_sign_in_logs()
    assert SignInLog.objects.filter(pk=old.pk).exists()


def test_there_is_never_more_than_one_row(boss):
    change(boss, login_max_failures=4)
    SystemSettings(login_max_failures=9).save()
    assert SystemSettings.objects.count() == 1 and current().login_max_failures == 9