"""Who may do what. Roles: super admin, admin and user.
   - A signed-in person who is refused is recorded in the sign-in log. Someone who is
     not signed in gets a 401 from authentication and is not recorded here.
"""

from rest_framework.permissions import BasePermission
from rest_framework.throttling import BaseThrottle

from . import services
from .models import Role, SignInLog


def record_denied(request, reason: str) -> None:
    ip = BaseThrottle().get_ident(request)
    services.log_event(
        request.user,
        request.user.email,
        SignInLog.Event.ACCESS_DENIED,
        ip,
        request.META.get("HTTP_USER_AGENT", ""),
        success=False,
        reason=reason,
        detail=f"{request.method} {request.path}",
    )


class RolePermission(BasePermission):
    """Allows the listed roles. Refusals of signed-in users are recorded."""

    allowed_roles: tuple = ()
    message = "You are not allowed to do this."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.role in self.allowed_roles:
            return True
        record_denied(request, "role_not_allowed")
        return False


class IsSuperAdmin(RolePermission):
    allowed_roles = (Role.SUPER_ADMIN,)
    message = "Only the super admin can do this."


class IsAdminRole(RolePermission):
    """Admins and the super admin."""

    allowed_roles = (Role.ADMIN, Role.SUPER_ADMIN)
    message = "Only administrators can do this."


class IsVerified(BasePermission):
    """The email address must be verified before content can be submitted."""

    message = "Please verify your email address first."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.is_email_verified:
            return True
        record_denied(request, "email_not_verified")
        return False