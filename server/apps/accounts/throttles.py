import hashlib
from rest_framework.throttling import SimpleRateThrottle


class ResendVerificationThrottle(SimpleRateThrottle):
    """A user can at most resend three requests per hour for one email address.
        - Requests for unknown addresses are counted too, so the limit does not reveal whether an
        account exists.
    """

    scope = "resend_verification"

    def get_cache_key(self, request, view):
        email = str(request.data.get("email", "")).strip().lower()
        if not email:
            return None
        digest = hashlib.sha256(email.encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": digest}