from django.conf import settings
from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
import hashlib
import secrets
from urllib.parse import urlsplit

from django.core.cache import cache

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


# Nonce: ties an ID token to a sign-in that this server started 

def _nonce_key(nonce: str) -> str:
    return "google_nonce:" + hashlib.sha256(nonce.encode()).hexdigest()


def create_nonce() -> str:
    """A single-use random value. The frontend gives it to Google, which puts it in the token."""
    nonce = secrets.token_urlsafe(32)
    cache.set(_nonce_key(nonce), 1, timeout=settings.GOOGLE_NONCE_LIFETIME)
    return nonce


def consume_nonce(claim_nonce, cookie_nonce) -> bool:
    """True only if the token's nonce is the one set in this browser's cookie and was issued
    by us, unused and unexpired. It can be used once, so a stolen token cannot be replayed."""
    if not claim_nonce or not cookie_nonce:
        return False
    if not secrets.compare_digest(str(claim_nonce), str(cookie_nonce)):
        return False
    return bool(cache.delete(_nonce_key(str(claim_nonce))))


def restore_nonce(nonce) -> None:
    """Puts back a nonce that was used by a request that only asked for the terms, so the
    same token can be sent again once the user has accepted them."""
    cache.add(_nonce_key(str(nonce)), 1, timeout=settings.GOOGLE_NONCE_LIFETIME)


def clean_picture_url(value) -> str:
    """Keeps a picture link only if it is an https link on Google's image hosts."""
    url = str(value or "").strip()
    if not url or len(url) > 500:
        return ""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not (
        host == "googleusercontent.com" or host.endswith(".googleusercontent.com")
    ):
        return ""
    return url    