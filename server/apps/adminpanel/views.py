from django.http import StreamingHttpResponse
from django.utils import timezone
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle
from rest_framework.views import APIView

from apps.accounts import services
from apps.accounts.models import Role, SignInLog
from apps.accounts.permissions import IsAdminRole

from .audit import EXPORT_LIMIT, filter_entries, stream_csv
from .pagination import AuditPagination
from .serializers import (
    AuditEntryFullSerializer,
    AuditEntrySerializer,
    AuditQuerySerializer,
    DashboardStatsSerializer,
    StatsQuerySerializer,
)
from .services import build_stats
from .throttles import AuditExportThrottle


class DashboardStatsView(APIView):
    """The figures for the admin dashboard. Administrators and the super admin only."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        query = StatsQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        stats = build_stats(query.validated_data["days"])
        return Response(DashboardStatsSerializer(stats).data)


def _filters(request):
    query = AuditQuerySerializer(data=request.query_params, context={"request": request})
    query.is_valid(raise_exception=True)
    return query.validated_data


class AuditLogListView(generics.ListAPIView):
    """The audit log, newest first, 25 per page, with search and filters.
       - Administrators do not see network addresses or browser details. The super admin does.
    """

    permission_classes = [IsAdminRole]
    pagination_class = AuditPagination

    def get_serializer_class(self):
        if self.request.user.role == Role.SUPER_ADMIN:
            return AuditEntryFullSerializer
        return AuditEntrySerializer

    def get_queryset(self):
        return filter_entries(_filters(self.request))


class AuditLogExportView(APIView):
    """The same entries as a CSV file, with the same filters. At most 10,000 rows.
       - Every export is recorded in the log itself.
    """

    permission_classes = [IsAdminRole]
    throttle_classes = [AuditExportThrottle]

    def get(self, request):
        entries = filter_entries(_filters(request))
        with_address = request.user.role == Role.SUPER_ADMIN
        count = min(entries.count(), EXPORT_LIMIT)
        services.log_event(
            request.user,
            request.user.email,
            SignInLog.Event.AUDIT_EXPORTED,
            BaseThrottle().get_ident(request),
            request.META.get("HTTP_USER_AGENT", ""),
            detail=f"{count} rows",
        )
        name = f"audit-log-{timezone.localdate().isoformat()}.csv"
        response = StreamingHttpResponse(
            stream_csv(entries[:EXPORT_LIMIT], with_address), content_type="text/csv; charset=utf-8"
        )
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        response["Cache-Control"] = "no-store"
        response["X-Row-Count"] = str(count)
        return response