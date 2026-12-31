"""The audit log for administrators: the filters, and the rows of the CSV export.

The log is the sign-in log (apps.accounts.models.SignInLog). Administrators see who did what
and when. Only the super admin also sees network addresses and browser details."""

import csv
from datetime import datetime, time, timedelta

from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import SignInLog

EXPORT_LIMIT = 10_000  # rows in one export

CSV_COLUMNS = [
    "time",
    "event",
    "method",
    "outcome",
    "reason",
    "account",
    "email_attempted",
    "actor",
    "detail",
]
CSV_ADDRESS_COLUMNS = ["ip_address", "user_agent"]  # super admin only


def _day_start(day):
    return timezone.make_aware(datetime.combine(day, time.min))


def filter_entries(filters):
    """The log entries that match the (already validated) filters."""
    entries = SignInLog.objects.select_related("user", "actor")
    if text := filters.get("search", "").strip():
        entries = entries.filter(
            Q(email_attempted__icontains=text)
            | Q(user__email__icontains=text)
            | Q(user__full_name__icontains=text)
            | Q(actor__email__icontains=text)
        )
    for field in ("event", "method"):
        if field in filters:
            entries = entries.filter(**{field: filters[field]})
    if "success" in filters:
        entries = entries.filter(success=filters["success"] == "true")
    if "reason" in filters:
        entries = entries.filter(failure_reason=filters["reason"])
    if "user" in filters:
        entries = entries.filter(user_id=filters["user"])
    if "ip" in filters:
        entries = entries.filter(ip_address=filters["ip"])
    if "date_from" in filters:
        entries = entries.filter(created_at__gte=_day_start(filters["date_from"]))
    if "date_to" in filters:  # the whole of the last day counts
        entries = entries.filter(created_at__lt=_day_start(filters["date_to"] + timedelta(days=1)))
    return entries.order_by(filters["ordering"], "-id")  # "id" keeps pages stable


def safe_cell(value):
    """Text for a spreadsheet cell. A cell that starts with = + - @ or a tab or return would be
    run as a formula by Excel, and sign-in attempts contain text typed by strangers."""
    text = "" if value is None else str(value)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def csv_row(entry, with_address):
    local = timezone.localtime(entry.created_at)
    row = [
        local.isoformat(timespec="seconds"),
        entry.event,
        entry.method,
        "success" if entry.success else "failed",
        entry.failure_reason,
        entry.user.email if entry.user else "",
        entry.email_attempted,
        entry.actor.email if entry.actor else "",
        entry.detail,
    ]
    if with_address:
        row += [entry.ip_address, entry.user_agent]
    return [safe_cell(cell) for cell in row]


class _Echo:
    """A file that returns what is written to it, so rows can be streamed one by one."""

    def write(self, value):
        return value


def stream_csv(entries, with_address):
    """Yields the CSV text in pieces. The caller limits `entries` to EXPORT_LIMIT rows."""
    writer = csv.writer(_Echo())
    header = CSV_COLUMNS + (CSV_ADDRESS_COLUMNS if with_address else [])
    yield writer.writerow(header)
    for entry in entries.iterator(chunk_size=1000):
        yield writer.writerow(csv_row(entry, with_address))