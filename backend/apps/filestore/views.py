"""Public endpoint that serves DB-stored files (listing photos).

Photos are product images, not sensitive, and the apps load them directly
(no auth header), so this view is intentionally public. A long cache header
lets browsers/CDNs avoid re-fetching from the database.
"""

from __future__ import annotations

from django.http import Http404, HttpResponse
from django.views.decorators.cache import cache_control

from .models import StoredFile

_ONE_WEEK = 60 * 60 * 24 * 7


@cache_control(public=True, max_age=_ONE_WEEK)
def serve_stored_file(request, name: str) -> HttpResponse:
    try:
        row = StoredFile.objects.get(name=name)
    except StoredFile.DoesNotExist:
        raise Http404("File not found.")
    return HttpResponse(bytes(row.content), content_type=row.content_type)
