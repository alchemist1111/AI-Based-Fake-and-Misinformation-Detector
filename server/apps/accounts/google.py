from django.conf import settings
from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

"""Checks a Google ID token. Kept in its own module so tests can replace it."""
class GoogleTokenError(Exception):
    """The token is invalid, expired, or was not issued for this application."""


class GoogleNotConfigured(Exception):
    pass


def verify_google_id_token(token: str) -> dict:
    """Returns the token's claims after checking the signature, expiry, issuer and audience."""
    client_id = settings.GOOGLE_OAUTH_CLIENT_ID
    if not client_id:
        raise GoogleNotConfigured
    try:
        return id_token.verify_oauth2_token(token, google_requests.Request(), client_id)
    except (ValueError, GoogleAuthError) as error:
        raise GoogleTokenError(str(error)) from error