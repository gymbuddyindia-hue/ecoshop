"""Security response headers not covered by Django's SecurityMiddleware.

Adds a Content-Security-Policy header in production. The SPA already carries a
CSP <meta> tag, but a response header is stronger: it applies to every response
(including the Django admin and template pages, which the meta tag never
touches), and it can set frame-ancestors, which a <meta> CSP cannot.

Only applied when DEBUG is off, so the Vite dev server and the DRF browsable API
(dev only, both need looser policies) are unaffected.
"""

from __future__ import annotations

from django.conf import settings

# Strict policy for the SPA, API and template pages. Scripts only from our own
# origin — an injected <script> cannot run or exfiltrate the JWT. style
# 'unsafe-inline' is required by React's style={} attributes; img https: covers
# listing photos served from object storage; frame-ancestors 'none' blocks
# clickjacking (belt-and-braces with X-Frame-Options: DENY).
_BASE_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob: https:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)

# The Django admin (controllers' fallback console) ships some inline scripts, so
# it needs 'unsafe-inline' to work. It is an internal, staff-only surface and
# holds no JWT in localStorage, so the relaxation is low-risk.
_ADMIN_CSP = _BASE_CSP.replace("script-src 'self'", "script-src 'self' 'unsafe-inline'")


class ContentSecurityPolicyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if settings.DEBUG:
            return response
        # Don't clobber a policy a view set deliberately.
        if "Content-Security-Policy" not in response:
            response["Content-Security-Policy"] = (
                _ADMIN_CSP if request.path.startswith("/admin/") else _BASE_CSP
            )
        return response
