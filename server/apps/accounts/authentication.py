from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import Status


class ActiveJWTAuthentication(JWTAuthentication):
    """JWT authentication that also refuses a suspended or deleted account straight away.
        - Without this, a suspended user's access token would work until it expires.
    """

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if user.status != Status.ACTIVE:
            raise AuthenticationFailed("This account is not active.", code="user_inactive")
        return user