"""Digital Asset Links, the file that ties the Play Store app to this site.

The Android app is a Trusted Web Activity: a thin native shell around this same
website. Android shows it full screen, with no browser toolbar, only if the site
publicly vouches for the app. That statement is this file, served from
/.well-known/assetlinks.json.

If it is missing, wrong, or names a certificate the installed app was not signed
with, the app still works but opens with a browser address bar across the top,
which looks broken to anyone who did not expect it.

The package name and certificate fingerprints come from the Play Console and
live in environment variables, so re-signing or adding a certificate never needs
a code change or a deploy of new source.
"""

from __future__ import annotations

from django.conf import settings
from django.http import JsonResponse


def assetlinks(request):
    """The site's statement about which Android app may represent it.

    Returns an empty list until the fingerprints are configured. That is a
    deliberate, valid answer: it fails verification honestly rather than
    claiming a relationship the department has not set up.
    """
    if not (settings.TWA_PACKAGE_NAME and settings.TWA_SHA256_FINGERPRINTS):
        return JsonResponse([], safe=False)

    statement = {
        "relation": ["delegate_permission/common.handle_all_urls"],
        "target": {
            "namespace": "android_app",
            "package_name": settings.TWA_PACKAGE_NAME,
            "sha256_cert_fingerprints": settings.TWA_SHA256_FINGERPRINTS,
        },
    }
    response = JsonResponse([statement], safe=False)
    # Android refetches this; a stale cached copy after a signing change is a
    # confusing failure, so keep the window short.
    response["Cache-Control"] = "public, max-age=300"
    return response
