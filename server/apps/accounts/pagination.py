from rest_framework.pagination import PageNumberPagination


class UserPagination(PageNumberPagination):
    """The user list in admin interface. Only 20 users per page."""

    page_size = 20
    page_size_query_param = None