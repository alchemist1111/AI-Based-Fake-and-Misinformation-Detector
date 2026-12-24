import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction

from apps.accounts.models import Role, User, UserProfile

pytestmark = pytest.mark.django_db
PASSWORD = "Str0ng-Passw0rd!x"


def test_create_user_defaults():
    user = User.objects.create_user("Jane.Doe@Example.com", "Jane Doe", PASSWORD)
    assert user.email == "jane.doe@example.com"
    assert user.role == Role.USER
    assert user.is_active and not user.is_staff and not user.is_email_verified
    assert user.password != PASSWORD and user.check_password(PASSWORD)
    assert len(str(user.id)) == 36  # UUID


def test_profile_created_automatically_for_every_kind_of_account():
    user = User.objects.create_user("a@example.com", "Alice Doe", PASSWORD)
    admin = User.objects.create_pending_admin("b@example.com", "Bob Doe")
    root = User.objects.create_superuser("c@example.com", "Carol Doe", PASSWORD)
    for account in (user, admin, root):
        assert UserProfile.objects.filter(user=account).count() == 1
    user.save()  # saving again must not create a second profile
    assert UserProfile.objects.filter(user=user).count() == 1


def test_superuser_flags():
    root = User.objects.create_superuser("root@example.com", "Root Admin", PASSWORD)
    assert root.role == Role.SUPER_ADMIN
    assert root.is_staff and root.is_superuser and root.is_active and root.is_email_verified
    assert root.privacy_accepted_at is not None and root.is_super_admin and root.is_admin_role


def test_pending_admin_is_inactive_with_unusable_password():
    admin = User.objects.create_pending_admin("new@example.com", "New Admin")
    assert admin.role == Role.ADMIN and admin.is_staff and not admin.is_active
    assert not admin.has_usable_password()
    assert not admin.can_sign_in


def test_weak_password_is_refused():
    with pytest.raises(ValidationError):
        User.objects.create_user("w@example.com", "Weak Pass", "12345678")


@pytest.mark.parametrize("name", ["", "A", "John123", "<script>", "x" * 101])
def test_bad_full_name_is_refused(name):
    with pytest.raises(ValidationError):
        User.objects.create_user("n@example.com", name, PASSWORD)


def test_bad_email_is_refused():
    with pytest.raises(ValidationError):
        User.objects.create_user("not-an-email", "Some One", PASSWORD)


def test_duplicate_email_ignoring_case_is_refused():
    User.objects.create_user("same@example.com", "First User", PASSWORD)
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user("SAME@example.com", "Second User", PASSWORD)


def test_database_refuses_uppercase_email():
    user = User.objects.create_user("low@example.com", "Low Case", PASSWORD)
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=user.pk).update(email="LOW@example.com")


def test_createsuperuser_command(monkeypatch):
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", PASSWORD)
    call_command(
        "createsuperuser", interactive=False, email="Boss@Example.com", full_name="The Boss"
    )
    boss = User.objects.get(email="boss@example.com")
    assert boss.role == Role.SUPER_ADMIN and hasattr(boss, "profile")