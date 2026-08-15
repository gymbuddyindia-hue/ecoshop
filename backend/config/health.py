"""A health check worth monitoring.

Something needs to notice when Eco-Shop stops working, and the obvious thing to
point a monitor at is the home page. That is a poor choice: the dashboard is a
static bundle, so it answers 200 cheerfully while the database is unreachable
and nobody can sign in or place an order. A green light that stays green through
an outage is worse than no light at all.

This asks the database a trivial question instead. If it answers, the parts that
matter are working. If it does not, this returns 503 and the monitor goes red.

Deliberately public and deliberately dull: it says up or down and nothing else.
No version, no hostname, no error text. An outage should not become a way to
learn about the inside of the system.
"""

from __future__ import annotations

import logging

from django.db import connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache

logger = logging.getLogger(__name__)


@never_cache
def healthz(request):
    """200 when the database answers, 503 when it does not."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        # Logged in full for whoever is debugging, never returned to the caller.
        logger.exception("health check failed: database unreachable")
        return JsonResponse({"status": "down"}, status=503)

    return JsonResponse({"status": "ok"})
