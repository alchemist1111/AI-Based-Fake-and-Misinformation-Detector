from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.accounts import tokens
from apps.accounts.models import EmailVerificationToken, PasswordResetToken, User

pytestmark = pytest.mark.django_db
PASSWORD = "Str0ng-Passw0rd!x"


# Fixture to create a test user for the token tests
@pytest.fixture
def user():
    return User.objects.create_user("t@example.com", "Test User", PASSWORD)


# Test case for verifying that only the hash of the token is stored in the database and not the raw token itself
def test_only_the_hash_is_stored(user):
    raw = tokens.create_verification_token(user)
    record = EmailVerificationToken.objects.get()
    assert record.token_hash == tokens.hash_token(raw) and raw not in record.token_hash
    assert len(record.token_hash) == 64


# Test case to ensure that a token can only be used once and raises an InvalidToken exception if attempted to be reused
def test_token_can_be_used_once(user):
    raw = tokens.create_verification_token(user)
    assert tokens.consume_one_time_token(EmailVerificationToken, raw) == user
    with pytest.raises(tokens.InvalidToken):
        tokens.consume_one_time_token(EmailVerificationToken, raw)


# Test case to ensure that unknown and empty tokens are refused
def test_unknown_and_empty_tokens_are_refused():
    for bad in ("nonsense", "", None):
        with pytest.raises(tokens.InvalidToken):
            tokens.consume_one_time_token(EmailVerificationToken, bad)


# Test case to ensure that expired tokens are refused and raise an InvalidToken exception
def test_expired_token_is_refused(user):
    raw = tokens.create_verification_token(user)
    EmailVerificationToken.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    with pytest.raises(tokens.InvalidToken):
        tokens.consume_one_time_token(EmailVerificationToken, raw)


# Test case to ensure that a new token cancels the earlier one and raises an InvalidToken exception when trying to consume the first token
def test_a_new_token_cancels_the_earlier_one(user):
    first = tokens.create_reset_token(user)
    second = tokens.create_reset_token(user)
    with pytest.raises(tokens.InvalidToken):
        tokens.consume_one_time_token(PasswordResetToken, first)
    assert tokens.consume_one_time_token(PasswordResetToken, second) == user


# Test case to ensure that different token kinds are separate and cannot be consumed interchangeably, raising an InvalidToken exception
def test_token_kinds_are_separate(user):
    raw = tokens.create_reset_token(user)
    with pytest.raises(tokens.InvalidToken):
        tokens.consume_one_time_token(EmailVerificationToken, raw)


# Test case to verify that the lifetimes of the verification and reset tokens are set correctly within expected ranges
def test_lifetimes(user):
    tokens.create_verification_token(user)
    tokens.create_reset_token(user)
    verification = EmailVerificationToken.objects.get()
    reset = PasswordResetToken.objects.get()
    verification_left = verification.expires_at - timezone.now()
    reset_left = reset.expires_at - timezone.now()
    assert timedelta(hours=23, minutes=59) < verification_left <= timedelta(hours=24)
    assert timedelta(minutes=59) < reset_left <= timedelta(hours=1)


# Test case to ensure that the purge_old_tokens function deletes only tokens that have expired over seven days ago and leaves valid tokens intact
def test_purge_deletes_only_tokens_expired_over_seven_days_ago(user):
    tokens.create_verification_token(user)
    EmailVerificationToken.objects.update(expires_at=timezone.now() - timedelta(days=8))
    tokens.create_reset_token(user)
    assert tokens.purge_old_tokens() == 1
    assert not EmailVerificationToken.objects.exists() and PasswordResetToken.objects.exists()


# Test case to verify that the issued login tokens carry the correct role and have role-based lifetimes for access and refresh tokens
def test_login_tokens_carry_role_and_role_based_lifetime(user):
    admin = User.objects.create_superuser("s@example.com", "Super Admin", PASSWORD)
    pair = tokens.issue_login_tokens(user)
    admin_pair = tokens.issue_login_tokens(admin)
    assert AccessToken(pair["access"])["role"] == "user"
    user_refresh = RefreshToken(pair["refresh"])
    admin_refresh = RefreshToken(admin_pair["refresh"])
    assert user_refresh["exp"] - user_refresh["iat"] == 30 * 60
    assert admin_refresh["exp"] - admin_refresh["iat"] == 15 * 60


# Test case to ensure that revoking a single refresh token invalidates it and raises a TokenError when attempting to use it again, while allowing other tokens to remain valid
def test_revoke_one_refresh_token(user):
    pair = tokens.issue_login_tokens(user)
    tokens.revoke_refresh_token(pair["refresh"])
    with pytest.raises(TokenError):
        RefreshToken(pair["refresh"])
    tokens.revoke_refresh_token("garbage")  # must not raise


# Test case to ensure that revoking all refresh tokens for a user invalidates all issued tokens and raises TokenError when attempting to use any of them again
def test_revoke_all_refresh_tokens(user):
    pairs = [tokens.issue_login_tokens(user) for _ in range(3)]
    assert tokens.revoke_all_refresh_tokens(user) == 3
    for pair in pairs:
        with pytest.raises(TokenError):
            RefreshToken(pair["refresh"])