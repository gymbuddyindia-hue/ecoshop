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
