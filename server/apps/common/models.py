from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def _number(default: int, low: int, high: int, help_text: str):
    return models.PositiveIntegerField(
        default=default,
        validators=[MinValueValidator(low), MaxValueValidator(high)],
        help_text=help_text,
    )


class SystemSettings(models.Model):
    """The limits the super admin can change without a new release.
       - There is only ever one row (id 1). It is created with the factory values the first time it
         is read, so a new database needs no setup. Every value has a lowest and highest allowed
         number, kept in LIMITS, which the API checks and the admin screen shows.
    """

    # The settings that can be changed, with their lowest and highest allowed number
    LIMITS = {
        "login_max_failures": (3, 10),
        "login_lock_minutes": (5, 120),
        "verification_link_hours": (1, 168),
        "reset_link_minutes": (10, 1440),
        "invite_link_hours": (1, 168),
        "session_minutes_user": (5, 480),
        "session_minutes_admin": (5, 480),
        "log_retention_days": (30, 1825),
    }

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)

    # Sign-
    login_max_failures = _number(
        5, *LIMITS["login_max_failures"], "Wrong passwords before the lock"
    )
    login_lock_minutes = _number(15, *LIMITS["login_lock_minutes"], "How long the lock lasts")

    # How long one-time links in emails work
    verification_link_hours = _number(24, *LIMITS["verification_link_hours"], "Verification link")
    reset_link_minutes = _number(60, *LIMITS["reset_link_minutes"], "Password reset link")
    invite_link_hours = _number(72, *LIMITS["invite_link_hours"], "Admin invitation link")

    # Time without activity before someone must sign in again
    session_minutes_user = _number(30, *LIMITS["session_minutes_user"], "Users")
    session_minutes_admin = _number(15, *LIMITS["session_minutes_admin"], "Admins and super admin")

    # Audit log rows older than this are deleted
    log_retention_days = _number(365, *LIMITS["log_retention_days"], "Audit log retention")

    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        verbose_name = "system settings"
        verbose_name_plural = "system settings"

    def __str__(self) -> str:
        return "System settings"

    def save(self, *args, **kwargs):
        self.id = 1  # one row only
        self._state.adding = False  # replace the row if it is there, rather than fail
        kwargs.pop("force_insert", None)
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "SystemSettings":
        return cls.objects.get_or_create(pk=1)[0]

    @classmethod
    def factory_values(cls) -> dict:
        return {name: cls._meta.get_field(name).default for name in cls.LIMITS}

    # The values as lengths of time, which is how the rest of the code uses them
    @property
    def lock_duration(self) -> timedelta:
        return timedelta(minutes=self.login_lock_minutes)

    @property
    def verification_lifetime(self) -> timedelta:
        return timedelta(hours=self.verification_link_hours)

    @property
    def reset_lifetime(self) -> timedelta:
        return timedelta(minutes=self.reset_link_minutes)

    @property
    def invite_lifetime(self) -> timedelta:
        return timedelta(hours=self.invite_link_hours)

    @property
    def log_retention(self) -> timedelta:
        return timedelta(days=self.log_retention_days)

    def session_lifetime(self, role: str) -> timedelta:
        minutes = self.session_minutes_user if role == "user" else self.session_minutes_admin
        return timedelta(minutes=minutes)