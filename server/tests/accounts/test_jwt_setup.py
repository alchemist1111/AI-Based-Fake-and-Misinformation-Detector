import pytest
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User

pytestmark = pytest.mark.django_db


def test_uuid_user_id_works_in_a_jwt():
    user = User.objects.create_user("jwt@example.com", "Jwt User", "Str0ng-Passw0rd!x")
    refresh = RefreshToken.for_user(user)
    assert refresh["user_id"] == str(user.id)
    assert JWTAuthentication().get_user(refresh.access_token).pk == user.pk