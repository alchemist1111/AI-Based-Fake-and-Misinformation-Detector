import hashlib
from rest_framework.throttling import SimpleRateThrottle, UserRateThrottle


class EmailAddressThrottle(SimpleRateThrottle):
    """Counts requests per email address, so one account cannot be flooded with emails.
       - Requests for unknown addresses are counted too, so the limit does not reveal whether an
         account exists.
    """

    def get_cache_key(self, request, view):
        email = str(request.data.get("email", "")).strip().lower()
        if not email:
            return None
        digest = hashlib.sha256(email.encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": digest}


class ResendVerificationThrottle(EmailAddressThrottle):
    scope = "resend_verification"  # three per hour


class PasswordResetAccountThrottle(EmailAddressThrottle):
    scope = "password_reset_account"  # three per hour


class AdminActionThrottle(UserRateThrottle):
    """Account actions by administrators (unlock, end sessions, resend invitation): 60 an hour."""

    scope = "admin_action"
    rate = "60/hour"