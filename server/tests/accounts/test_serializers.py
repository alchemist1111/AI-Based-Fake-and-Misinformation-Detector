import pytest

from apps.accounts.models import User
from apps.accounts.serializers import (
    AdminUserSerializer,
    UserSerializer,
    UserUpdateSerializer,
)

pytestmark = pytest.mark.django_db
PASSWORD = "Str0ng-Passw0rd!x"


def make_user():
    return User.objects.create_user("jane@example.com", "Jane Doe", PASSWORD)


def test_user_serializer_hides_secrets():
    data = UserSerializer(make_user()).data
    assert set(data) == {
        "id", "email", "full_name", "role", "is_email_verified",
        "created_at", "last_login", "has_password", "profile",
    }  # fmt: skip
    assert "password" not in data and "google_subject" not in data
    assert "failed_login_count" not in data
    assert set(data["profile"]) == {"picture_url", "created_at", "updated_at"}
    assert data["has_password"] is True


def test_admin_serializer_adds_account_state_but_not_password():
    data = AdminUserSerializer(make_user()).data
    assert data["status"] == "active" and data["is_active"] is True
    assert "locked_until" in data and "password" not in data


def test_update_serializer_changes_only_the_name():
    user = make_user()
    serializer = UserUpdateSerializer(
        user, data={"full_name": "  Jane   Q  Doe ", "role": "admin", "email": "x@y.com"}
    )
    assert serializer.is_valid(), serializer.errors
    serializer.save()
    user.refresh_from_db()
    assert user.full_name == "Jane Q Doe"
    assert user.role == "user" and user.email == "jane@example.com"


@pytest.mark.parametrize("name", ["", "J", "Jane<script>", "Jane2"])
def test_update_serializer_rejects_bad_names(name):
    serializer = UserUpdateSerializer(make_user(), data={"full_name": name})
    assert not serializer.is_valid()
    assert "full_name" in serializer.errors