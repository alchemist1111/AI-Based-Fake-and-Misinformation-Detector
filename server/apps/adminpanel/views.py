from django.http import StreamingHttpResponse
from django.utils import timezone
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle
from rest_framework.views import APIView

from apps.accounts import services
from apps.accounts.models import Role, SignInLog
from apps.accounts.permissions import IsAdminRole, IsSuperAdmin
from apps.accounts.throttles import AdminActionThrottle
from apps.common.models import SystemSettings

from .audit import EXPORT_LIMIT, filter_entries, stream_csv
from .pagination import AuditPagination
from .serializers import (
    AuditEntryFullSerializer,
    AuditEntrySerializer,
    AuditQuerySerializer,
    DashboardStatsSerializer,
    StatsQuerySerializer,
    SystemSettingsSerializer,
)
from .services import build_stats, update_system_settings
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


class SystemSettingsView(APIView):
    """The system settings. 
       - Administrators can read them; only the super admin can change them.
       - PATCH takes any of the settings and changes just those. 
       - Every change is recorded in the audit log with the old and new value.
    """

    http_method_names = ["get", "patch", "head", "options"]

    def get_permissions(self):
        return [IsSuperAdmin()] if self.request.method == "PATCH" else [IsAdminRole()]

    def get_throttles(self):
        return [AdminActionThrottle()] if self.request.method == "PATCH" else []

    def get(self, request):
        return Response(SystemSettingsSerializer(SystemSettings.load()).data)

    def patch(self, request):
        serializer = SystemSettingsSerializer(
            SystemSettings.load(), data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        ip = BaseThrottle().get_ident(request)
        user_agent = request.META.get("HTTP_USER_AGENT", "")
        current, changed = update_system_settings(
            dict(serializer.validated_data), request.user, ip, user_agent
        )
        data = SystemSettingsSerializer(current).data
        data["changed"] = changed
        data["message"] = "Settings saved." if changed else "Nothing was changed."
        return Response(data)    