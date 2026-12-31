from rest_framework.throttling import UserRateThrottle


class AuditExportThrottle(UserRateThrottle):
    """Exports are heavy and contain personal data, so each administrator gets ten an hour."""

    scope = "audit_export"
    rate = "10/hour"