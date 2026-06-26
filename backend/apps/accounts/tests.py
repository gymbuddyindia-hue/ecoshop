"""Auth tests: mobile + password signup, login, phone normalization."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Role, User
from .validators import normalize_phone


class NormalizePhoneTests(APITestCase):
    def test_plain_ten_digits(self):
        self.assertEqual(normalize_phone("9876543210"), "9876543210")

    def test_strips_country_code_and_spaces(self):
        self.assertEqual(normalize_phone("+91 98765 43210"), "9876543210")
        self.assertEqual(normalize_phone("91-9876543210"), "9876543210")

    def test_strips_trunk_zero(self):
        self.assertEqual(normalize_phone("09876543210"), "9876543210")

    def test_rejects_too_short(self):
        with self.assertRaises(ValidationError):
            normalize_phone("12345")

    def test_rejects_bad_leading_digit(self):
        # Indian mobiles start 6-9.
        with self.assertRaises(ValidationError):
            normalize_phone("1234567890")


class CustomerSignupTests(APITestCase):
    def setUp(self):
        self.url = reverse("accounts:signup")

    def test_signup_succeeds(self):
        resp = self.client.post(
            self.url, {"phone": "9876543210", "name": "Asha", "password": "pass12"}
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(phone="9876543210")
        self.assertEqual(user.role, Role.CUSTOMER)
        self.assertTrue(user.check_password("pass12"))
        # Password is never echoed back.
        self.assertNotIn("password", resp.data)

    def test_signup_normalizes_phone(self):
        self.client.post(
            self.url, {"phone": "+91 98765 43210", "password": "pass12"}
        )
        self.assertTrue(User.objects.filter(phone="9876543210").exists())

    def test_duplicate_phone_rejected(self):
        User.objects.create_customer(phone="9876543210", password="pass12")
        resp = self.client.post(
            self.url, {"phone": "9876543210", "password": "other1"}
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_short_password_rejected(self):
        resp = self.client.post(
            self.url, {"phone": "9876543210", "password": "123"}
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_phone_rejected(self):
        resp = self.client.post(
            self.url, {"phone": "12345", "password": "pass12"}
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)


class LoginAndMeTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_customer(
            phone="9876543210", password="pass12", name="Asha"
        )

    def test_login_returns_tokens(self):
        resp = self.client.post(
            reverse("token_obtain_pair"),
            {"phone": "9876543210", "password": "pass12"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("access", resp.data)

    def test_me_requires_auth(self):
        resp = self.client.get(reverse("accounts:me"))
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_returns_profile(self):
        self.client.force_authenticate(self.user)
        resp = self.client.get(reverse("accounts:me"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["phone"], "9876543210")
        self.assertEqual(resp.data["role"], Role.CUSTOMER)
