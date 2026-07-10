"""Default pagination for list endpoints.

Every generic list view returns {count, next, previous, results} capped at
PAGE_SIZE, so no single request can pull an unbounded, ever-growing table
(orders and ledger entries only grow). Clients may request a smaller or larger
page via ?page_size= up to MAX_PAGE_SIZE.
"""

from rest_framework.pagination import PageNumberPagination


class DefaultPagination(PageNumberPagination):
    page_size = 100
    page_size_query_param = "page_size"
    max_page_size = 500
