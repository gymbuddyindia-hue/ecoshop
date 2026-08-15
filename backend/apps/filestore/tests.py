"""Digital Asset Links tests.

This one file decides whether the Play Store app opens looking like an app or
like a web page with an address bar stuck to the top of it, so the shape of the
response is worth pinning down.
"""

from __future__ import annotations

from django.test import TestCase, override_settings
from django.urls import reverse

FINGERPRINT = "AA:BB:CC:DD:EE:FF:00:11:22:33:44:55:66:77:88:99"
SECOND = "11:22:33:44:55:66:77:88:99:AA:BB:CC:DD:EE:FF:00"


class AssetLinksTests(TestCase):
    url = "/.well-known/assetlinks.json"

    def test_the_url_is_the_one_android_looks_for(self):
        self.assertEqual(reverse("assetlinks"), self.url)

    def test_it_is_public(self):
        """Android fetches this without any credentials."""
        self.assertEqual(self.client.get(self.url).status_code, 200)

    @override_settings(
        TWA_PACKAGE_NAME="com.ecoshop.app", TWA_SHA256_FINGERPRINTS=[FINGERPRINT]
    )
    def test_it_vouches_for_the_configured_app(self):
        body = self.client.get(self.url).json()
        self.assertEqual(len(body), 1)
        statement = body[0]
        self.assertEqual(
            statement["relation"], ["delegate_permission/common.handle_all_urls"]
        )
        self.assertEqual(statement["target"]["namespace"], "android_app")
        self.assertEqual(statement["target"]["package_name"], "com.ecoshop.app")
        self.assertEqual(
            statement["target"]["sha256_cert_fingerprints"], [FINGERPRINT]
        )

    @override_settings(
        TWA_PACKAGE_NAME="com.ecoshop.app",
        TWA_SHA256_FINGERPRINTS=[FINGERPRINT, SECOND],
    )
    def test_it_can_name_several_certificates(self):
        """Play App Signing means two: what was uploaded, and what Play signs
        with. Both have to be listed or verification fails for one of them."""
        body = self.client.get(self.url).json()
        self.assertEqual(
            body[0]["target"]["sha256_cert_fingerprints"], [FINGERPRINT, SECOND]
        )

    @override_settings(TWA_PACKAGE_NAME="", TWA_SHA256_FINGERPRINTS=[])
    def test_unconfigured_returns_an_empty_statement_list(self):
        """Valid JSON that vouches for nobody, rather than a broken response or
        a claim the department has not made."""
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), [])

    @override_settings(TWA_PACKAGE_NAME="com.ecoshop.app", TWA_SHA256_FINGERPRINTS=[])
    def test_a_package_without_fingerprints_vouches_for_nobody(self):
        self.assertEqual(self.client.get(self.url).json(), [])

    @override_settings(
        TWA_PACKAGE_NAME="com.ecoshop.app", TWA_SHA256_FINGERPRINTS=[FINGERPRINT]
    )
    def test_it_is_served_as_json(self):
        resp = self.client.get(self.url)
        self.assertEqual(resp["Content-Type"], "application/json")

    def test_the_spa_catch_all_does_not_swallow_it(self):
        """The dashboard answers unknown paths with index.html. If that rule
        caught this one, Android would read HTML, fail to verify, and every
        install would open with a browser toolbar."""
        resp = self.client.get(self.url)
        self.assertNotIn(b"<!doctype html", resp.content.lower())


class ServeStoredFileTests(TestCase):
    """The public photo endpoint must never render an upload as a page.

    StoredFile.content_type is whatever the uploading client claimed. A file can
    be a valid image to Pillow and valid HTML at the same time, so echoing that
    claim back would let a seller run script on the same origin the dashboard
    keeps its login token on.
    """

    def _store(self, name: str, content_type: str, content: bytes = b"data"):
        from .models import StoredFile

        return StoredFile.objects.create(
            name=name, content=content, content_type=content_type, size=len(content)
        )

    def test_a_real_image_type_is_served_as_that_type(self):
        self._store("listings/1/a.png", "image/png")
        resp = self.client.get("/files/listings/1/a.png")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "image/png")

    def test_a_claimed_html_type_is_not_honoured(self):
        self._store("listings/1/evil.gif", "text/html")
        resp = self.client.get("/files/listings/1/evil.gif")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/octet-stream")

    def test_a_claimed_svg_type_is_not_honoured(self):
        """SVG is an image to a human and a script host to a browser."""
        self._store("listings/1/x.svg", "image/svg+xml")
        resp = self.client.get("/files/listings/1/x.svg")
        self.assertEqual(resp["Content-Type"], "application/octet-stream")

    def test_the_response_forbids_sniffing_and_scripting(self):
        self._store("listings/1/b.jpg", "image/jpeg")
        resp = self.client.get("/files/listings/1/b.jpg")
        self.assertEqual(resp["X-Content-Type-Options"], "nosniff")
        self.assertIn("default-src 'none'", resp["Content-Security-Policy"])

    def test_a_missing_file_is_a_404(self):
        self.assertEqual(self.client.get("/files/nope.png").status_code, 404)


class HealthCheckTests(TestCase):
    """The endpoint an uptime monitor watches.

    It must go red when the database is unreachable. A check that only proves
    the web server is answering would stay green through an outage that stops
    anyone signing in, which is worse than having no monitor at all.
    """

    def test_it_is_public(self):
        """The monitor cannot log in, so this must work with no credentials."""
        self.assertEqual(self.client.get("/healthz/").status_code, 200)

    def test_a_healthy_database_reports_ok(self):
        resp = self.client.get("/healthz/")
        self.assertEqual(resp.json(), {"status": "ok"})

    def test_it_is_never_cached(self):
        """A cached 200 would keep the light green after the lights went out."""
        self.assertIn("no-cache", self.client.get("/healthz/")["Cache-Control"])

    def test_an_unreachable_database_reports_down(self):
        from unittest.mock import patch

        with patch("config.health.connection.cursor", side_effect=Exception("boom")):
            resp = self.client.get("/healthz/")
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.json(), {"status": "down"})

    def test_it_gives_nothing_away_when_it_fails(self):
        """An outage should not become a way to learn about the internals."""
        from unittest.mock import patch

        with patch("config.health.connection.cursor", side_effect=Exception("secret-detail")):
            body = self.client.get("/healthz/").content.decode()
        self.assertNotIn("secret-detail", body)
        self.assertNotIn("Traceback", body)
