from rest_framework.pagination import PageNumberPagination


class AuditPagination(PageNumberPagination):
    """The audit log: 25 per page, always. The page is chosen with ?page=2."""

    page_size = 25
    page_size_query_param = None