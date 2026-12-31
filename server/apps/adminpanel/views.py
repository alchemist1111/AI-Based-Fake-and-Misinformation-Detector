from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole

from .serializers import DashboardStatsSerializer, StatsQuerySerializer
from .services import build_stats


class DashboardStatsView(APIView):
    """The figures for the admin dashboard. Administrators and the super admin only."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        query = StatsQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        stats = build_stats(query.validated_data["days"])
        return Response(DashboardStatsSerializer(stats).data)