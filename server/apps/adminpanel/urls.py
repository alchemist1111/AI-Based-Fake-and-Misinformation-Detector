from django.urls import path

from . import views

urlpatterns = [
    path("stats/", views.DashboardStatsView.as_view(), name="admin-stats"),
    path("audit-log/", views.AuditLogListView.as_view(), name="admin-audit-log"),
    path("audit-log/export/", views.AuditLogExportView.as_view(), name="admin-audit-export"),
    path("settings/", views.SystemSettingsView.as_view(), name="admin-settings"),
]