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

# The only content types this endpoint will ever claim. StoredFile.content_type
# is whatever the uploading client said it was, and this view is public and
# same-origin with the dashboard, so echoing that back is not safe: a file that
# is a valid image to Pillow can also be valid HTML (a "polyglot"), and serving
# it as text/html would run script on our own origin, where the dashboard keeps
# its login token. Anything not on this list is served as a plain download.
_SAFE_IMAGE_TYPES = frozenset(
    {"image/jpeg", "image/png", "image/webp", "image/gif"}
)
_FALLBACK_TYPE = "application/octet-stream"


@cache_control(public=True, max_age=_ONE_WEEK)
def serve_stored_file(request, name: str) -> HttpResponse:
    try:
        row = StoredFile.objects.get(name=name)
    except StoredFile.DoesNotExist:
        raise Http404("File not found.")

    declared = (row.content_type or "").split(";")[0].strip().lower()
    content_type = declared if declared in _SAFE_IMAGE_TYPES else _FALLBACK_TYPE

    response = HttpResponse(bytes(row.content), content_type=content_type)
    # Belt and braces: never let a browser second-guess the type above, and
    # never let this origin render an upload as a page.
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
