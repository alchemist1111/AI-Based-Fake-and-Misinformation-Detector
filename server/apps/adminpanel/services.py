from datetime import datetime, time, timedelta
from django.db import transaction
from apps.accounts import services as account_services
from apps.common.models import SystemSettings

from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.accounts.models import Role, SignInLog, Status, User

PERIOD_CHOICES = (7, 30, 90)
TOP_FAILURE_REASONS = 5


def _days(period_days):
    """Every date in the period, oldest first, in the server's local time zone."""
    today = timezone.localdate()
    return [today - timedelta(days=n) for n in range(period_days - 1, -1, -1)]


def _period_start(period_days):
    """Midnight is the start of the first day, so each day on a chart is a whole day."""
    first = _days(period_days)[0]
    return timezone.make_aware(datetime.combine(first, time.min))


def build_stats(period_days):
    """Returns a plain dictionary. The serializer in serializers.py describes its shape."""
    start = _period_start(period_days)
    days = _days(period_days)
    now = timezone.now()

    # Users: one query for the totals, one for each grouping
    users = User.objects.aggregate(
        total=Count("id"),
        verified=Count("id", filter=Q(is_email_verified=True)),
        locked_now=Count("id", filter=Q(locked_until__gt=now)),
        new_in_period=Count("id", filter=Q(created_at__gte=start)),
    )
    users["unverified"] = users["total"] - users["verified"]
    by_role = dict(User.objects.values_list("role").annotate(n=Count("id")))
    by_status = dict(User.objects.values_list("status").annotate(n=Count("id")))
    users["by_role"] = {role: by_role.get(role, 0) for role in Role.values}
    users["by_status"] = {status: by_status.get(status, 0) for status in Status.values}
    # An invited admin who has not set a password: switched off, with no usable password
    users["pending_invites"] = sum(
        1
        for user in User.objects.filter(role=Role.ADMIN, is_active=False, status=Status.ACTIVE)
        if not user.has_usable_password()
    )

    sign_ins = SignInLog.objects.filter(event=SignInLog.Event.SIGN_IN, created_at__gte=start)
    users["signed_in_in_period"] = (
        sign_ins.filter(success=True, user__isnull=False).values("user").distinct().count()
    )

    registered = dict(
        User.objects.filter(created_at__gte=start)
        .annotate(day=TruncDate("created_at"))
        .values_list("day")
        .annotate(n=Count("id"))
    )
    per_day = {
        row["day"]: row
        for row in sign_ins.annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(
            successful=Count("id", filter=Q(success=True)),
            failed=Count("id", filter=Q(success=False)),
        )
    }

    methods = {
        row["method"]: row["n"]
        for row in sign_ins.filter(success=True).values("method").annotate(n=Count("id"))
    }
    failures = (
        sign_ins.filter(success=False)
        .exclude(failure_reason__isnull=True)
        .values("failure_reason")
        .annotate(n=Count("id"))
        .order_by("-n", "failure_reason")[:TOP_FAILURE_REASONS]
    )

    return {
        "generated_at": now,
        "period_days": period_days,
        "users": users,
        "registrations": [{"date": day, "count": registered.get(day, 0)} for day in days],
        "sign_ins": [
            {
                "date": day,
                "successful": per_day.get(day, {}).get("successful", 0),
                "failed": per_day.get(day, {}).get("failed", 0),
            }
            for day in days
        ],
        "sign_in_methods": {method: methods.get(method, 0) for method in SignInLog.Method.values},
        "failure_reasons": [
            {"reason": row["failure_reason"], "count": row["n"]} for row in failures
        ],
    }


def update_system_settings(changes: dict, actor, ip=None, user_agent=""):
    """Save new values and record who changed what. 
       - Returns (settings, names of those changed).
       - A value that is the same as before is not a change. If nothing changes, nothing is saved
         and nothing is recorded.
    """
    with transaction.atomic():
        current = SystemSettings.objects.select_for_update().get_or_create(pk=1)[0]
        changed = []
        notes = []
        for name, value in changes.items():
            before = getattr(current, name)
            if before != value:
                setattr(current, name, value)
                changed.append(name)
                notes.append(f"{name} {before} to {value}")
        if changed:
            current.updated_by = actor
            current.save()
            account_services.log_event(
                actor,
                actor.email,
                SignInLog.Event.SETTINGS_CHANGED,
                ip,
                user_agent,
                actor=actor,
                detail="; ".join(notes),
            )
    return current, changed    