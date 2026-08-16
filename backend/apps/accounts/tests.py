"""Auth tests: mobile + password signup, login, phone normalization."""

from __future__ import annotations

from django.core.cache import cache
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
        cache.clear()  # signup is throttled; don't inherit counters from other tests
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


class FarmerManagementTests(APITestCase):
    def setUp(self):
        self.primary = User.objects.create_user(
            phone="9000000001", role=Role.PRIMARY_CONTROLLER, password="pass12"
        )
        self.secondary = User.objects.create_user(
            phone="9000000002", role=Role.SECONDARY_CONTROLLER, password="pass12"
        )
        self.customer = User.objects.create_customer(phone="9000000009", password="pass12")

    def test_controller_can_create_farmer(self):
        self.client.force_authenticate(self.secondary)
        resp = self.client.post(
            reverse("farmer-list"),
            {"phone": "9876500001", "name": "Ravi", "password": "field1"},
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        farmer = User.objects.get(phone="9876500001")
        self.assertEqual(farmer.role, Role.FARMER)
        self.assertTrue(farmer.check_password("field1"))

    def test_customer_cannot_create_farmer(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.post(
            reverse("farmer-list"), {"phone": "9876500002", "password": "field1"}
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_list_only_returns_farmers(self):
        User.objects.create_user(phone="9876500003", role=Role.FARMER, password="pw1234")
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("farmer-list"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data["results"]), 1)
        self.assertEqual(resp.data["results"][0]["phone"], "9876500003")

    def test_deactivate_farmer(self):
        farmer = User.objects.create_user(phone="9876500004", role=Role.FARMER, password="pw1234")
        self.client.force_authenticate(self.primary)
        resp = self.client.patch(
            reverse("farmer-detail", args=[farmer.id]), {"is_active": False}
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        farmer.refresh_from_db()
        self.assertFalse(farmer.is_active)

    def test_reset_password(self):
        farmer = User.objects.create_user(phone="9876500005", role=Role.FARMER, password="old123")
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("farmer-reset-password", args=[farmer.id]), {"password": "new456"}
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        farmer.refresh_from_db()
        self.assertTrue(farmer.check_password("new456"))

    def test_reset_password_revokes_other_sessions(self):
        """A reset assumes the old password is compromised, so any device already
        logged in (its refresh token) must be signed out (§ security)."""
        from rest_framework_simplejwt.exceptions import TokenError
        from rest_framework_simplejwt.tokens import RefreshToken

        farmer = User.objects.create_user(phone="9876500007", role=Role.FARMER, password="old123")
        # Simulate the farmer already logged in on a device.
        refresh = RefreshToken.for_user(farmer)

        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("farmer-reset-password", args=[farmer.id]), {"password": "new456"}
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        # The old refresh token is now blacklisted: reusing it raises.
        with self.assertRaises(TokenError):
            refresh.check_blacklist()

    def test_duplicate_phone_rejected(self):
        User.objects.create_user(phone="9876500006", role=Role.FARMER, password="pw1234")
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("farmer-list"), {"phone": "9876500006", "password": "field1"}
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)


class CustomerManagementTests(APITestCase):
    def setUp(self):
        self.primary = User.objects.create_user(
            phone="9000000001", role=Role.PRIMARY_CONTROLLER, password="pass12"
        )
        self.customer = User.objects.create_customer(
            phone="9876500010", password="old123", name="Asha"
        )
        User.objects.create_user(phone="9000000050", role=Role.FARMER, password="pw1234")

    def test_controller_search_returns_only_customers(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("customer-list"), {"q": "9876500010"})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data["results"]), 1)
        self.assertEqual(resp.data["results"][0]["phone"], "9876500010")

    def test_controller_can_reset_customer_password(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("customer-reset-password", args=[self.customer.id]),
            {"password": "fresh1"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.customer.refresh_from_db()
        self.assertTrue(self.customer.check_password("fresh1"))

    def test_customer_cannot_access_customer_admin(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.get(reverse("customer-list"))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_controller_can_deactivate_customer(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.patch(
            reverse("customer-detail", args=[self.customer.id]), {"is_active": False}
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)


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


class ProfileEditTests(APITestCase):
    """The account screen: a user correcting their own name."""

    def setUp(self):
        self.customer = User.objects.create_customer(
            phone="9876543210", password="pass12", name="Asha"
        )
        self.farmer = User.objects.create_user(
            phone="9876543211", role=Role.FARMER, password="pass12", name="Ravi"
        )

    def test_user_can_rename_themselves(self):
        self.client.force_authenticate(self.customer)
        resp = self.client.patch(reverse("accounts:me"), {"name": "Asha Kumari"})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.name, "Asha Kumari")

    def test_farmer_can_rename_themselves(self):
        self.client.force_authenticate(self.farmer)
        self.client.patch(reverse("accounts:me"), {"name": "Ravi Kumar"})
        self.farmer.refresh_from_db()
        self.assertEqual(self.farmer.name, "Ravi Kumar")

    def test_name_is_sanitised(self):
        self.client.force_authenticate(self.customer)
        self.client.patch(reverse("accounts:me"), {"name": "<script>x</script>Asha"})
        self.customer.refresh_from_db()
        self.assertNotIn("<", self.customer.name)

    def test_phone_cannot_be_changed_from_the_account_screen(self):
        """The number is the login identity and the office's record of who this
        is; only a controller may change it."""
        self.client.force_authenticate(self.customer)
        self.client.patch(
            reverse("accounts:me"), {"name": "Asha", "phone": "9999999999"}
        )
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.phone, "9876543210")

    def test_role_cannot_be_escalated(self):
        self.client.force_authenticate(self.customer)
        self.client.patch(
            reverse("accounts:me"), {"name": "Asha", "role": Role.PRIMARY_CONTROLLER}
        )
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, Role.CUSTOMER)

    def test_anonymous_cannot_edit(self):
        resp = self.client.patch(reverse("accounts:me"), {"name": "Nobody"})
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)


class ChangeOwnPasswordTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_customer(
            phone="9876543210", password="oldpass12", name="Asha"
        )
        self.url = reverse("accounts:change-password")

    def _payload(self, current="oldpass12", new="newpass34"):
        return {"current_password": current, "new_password": new}

    def test_changes_the_password(self):
        self.client.force_authenticate(self.user)
        resp = self.client.post(self.url, self._payload())
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("newpass34"))

    def test_wrong_current_password_is_refused(self):
        """An unattended unlocked phone must not be enough to take the account."""
        self.client.force_authenticate(self.user)
        resp = self.client.post(self.url, self._payload(current="notmypassword"))
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("oldpass12"))

    def test_reusing_the_same_password_is_refused(self):
        self.client.force_authenticate(self.user)
        resp = self.client.post(self.url, self._payload(new="oldpass12"))
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_weak_password_is_refused(self):
        self.client.force_authenticate(self.user)
        resp = self.client.post(self.url, self._payload(new="12345"))
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_caller_stays_signed_in_with_fresh_tokens(self):
        """The person who just proved they know the current password should not
        be the one signed out."""
        self.client.force_authenticate(self.user)
        resp = self.client.post(self.url, self._payload())
        self.assertIn("access", resp.data)
        self.assertIn("refresh", resp.data)

    def test_other_devices_are_signed_out(self):
        """A refresh token minted before the change must stop working."""
        login = self.client.post(
            reverse("token_obtain_pair"),
            {"phone": "9876543210", "password": "oldpass12"},
        )
        old_refresh = login.data["refresh"]

        self.client.force_authenticate(self.user)
        self.client.post(self.url, self._payload())

        self.client.force_authenticate(None)
        resp = self.client.post(reverse("token_refresh"), {"refresh": old_refresh})
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_anonymous_cannot_change_a_password(self):
        resp = self.client.post(self.url, self._payload())
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)


class SignupHardeningTests(APITestCase):
    """Server-side validation/sanitisation on the public signup endpoint."""

    def setUp(self):
        cache.clear()  # signup is throttled; start each test with clean counters

    def test_name_is_sanitized(self):
        resp = self.client.post(
            reverse("accounts:signup"),
            {
                "phone": "9876500001",
                "name": "  <script>alert(1)</script>Asha  <b>K</b> ",
                "password": "pass12",
            },
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.get(phone="9876500001").name, "alert(1)Asha K")

    def test_duplicate_phone_gets_generic_message(self):
        User.objects.create_customer(phone="9876500002", password="pass12")
        resp = self.client.post(
            reverse("accounts:signup"),
            {"phone": "9876500002", "password": "pass12"},
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        message = str(resp.data["phone"][0])
        self.assertNotIn("already exists", message)
        self.assertIn("sign in", message)

    def test_overlong_name_capped(self):
        resp = self.client.post(
            reverse("accounts:signup"),
            {"phone": "9876500003", "name": "x" * 150, "password": "pass12"},
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertLessEqual(len(User.objects.get(phone="9876500003").name), 100)


class SignupThrottleTests(APITestCase):
    """Anonymous account creation is limited (default 5/hour per client)."""

    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def test_sixth_signup_within_the_hour_is_throttled(self):
        url = reverse("accounts:signup")
        statuses = [
            self.client.post(
                url, {"phone": f"98765000{i:02d}", "password": "pass12"}
            ).status_code
            for i in range(6)
        ]
        self.assertTrue(all(s == status.HTTP_201_CREATED for s in statuses[:5]))
        self.assertEqual(statuses[5], status.HTTP_429_TOO_MANY_REQUESTS)


class RefreshRotationTests(APITestCase):
    """Refresh tokens are single-use: each refresh returns a new one and
    blacklists the old, so a stolen refresh token can't be replayed."""

    def setUp(self):
        cache.clear()
        User.objects.create_customer(phone="9876543212", password="pass12")

    def test_old_refresh_token_is_blacklisted_after_use(self):
        login = self.client.post(
            reverse("token_obtain_pair"), {"phone": "9876543212", "password": "pass12"}
        )
        old_refresh = login.data["refresh"]

        first = self.client.post(reverse("token_refresh"), {"refresh": old_refresh})
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertIn("refresh", first.data)  # rotated replacement is returned

        replay = self.client.post(reverse("token_refresh"), {"refresh": old_refresh})
        self.assertEqual(replay.status_code, status.HTTP_401_UNAUTHORIZED)

        # The rotated token still works.
        second = self.client.post(
            reverse("token_refresh"), {"refresh": first.data["refresh"]}
        )
        self.assertEqual(second.status_code, status.HTTP_200_OK)


class LoginLockoutTests(APITestCase):
    """5 consecutive failures lock the account for 15 minutes; the response is
    the same generic message as a wrong password (no lockout disclosure)."""

    def setUp(self):
        cache.clear()
        User.objects.create_customer(phone="9876543211", password="right1")

    def tearDown(self):
        cache.clear()

    def _login(self, password):
        return self.client.post(
            reverse("token_obtain_pair"), {"phone": "9876543211", "password": password}
        )

    def test_lockout_after_five_failures_even_with_right_password(self):
        for _ in range(5):
            resp = self._login("wrong!")
            self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
        # Locked now: even the correct password is refused, same generic message.
        resp = self._login("right1")
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(resp.data["detail"], "Incorrect mobile number or password.")

    def test_failure_messages_are_uniform(self):
        wrong_pw = self._login("wrong!")
        wrong_number = self.client.post(
            reverse("token_obtain_pair"), {"phone": "9876000000", "password": "wrong!"}
        )
        self.assertEqual(wrong_pw.data["detail"], wrong_number.data["detail"])

    def test_success_resets_failure_count(self):
        for _ in range(4):
            self._login("wrong!")
        self.assertEqual(self._login("right1").status_code, status.HTTP_200_OK)
        # Counter cleared: four more failures still don't lock.
        for _ in range(4):
            self._login("wrong!")
        self.assertEqual(self._login("right1").status_code, status.HTTP_200_OK)


class LoginThrottleTests(APITestCase):
    """The login endpoint is rate-limited (default 10/min) to slow brute force."""

    def setUp(self):
        cache.clear()  # throttle counters live in the cache; start clean
        User.objects.create_customer(phone="9876543210", password="pass12")

    def tearDown(self):
        cache.clear()  # don't leak throttle state into other tests

    def test_login_is_throttled_after_the_limit(self):
        url = reverse("token_obtain_pair")
        creds = {"phone": "9876543210", "password": "pass12"}
        statuses = [self.client.post(url, creds).status_code for _ in range(11)]
        self.assertEqual(statuses[0], status.HTTP_200_OK)
        self.assertEqual(statuses[-1], status.HTTP_429_TOO_MANY_REQUESTS)


class ControllerManagementTests(APITestCase):
    """Primary controller manages controller accounts (§3); secondary cannot."""

    def setUp(self):
        self.primary = User.objects.create_user(
            phone="9000000001", role=Role.PRIMARY_CONTROLLER, password="pass12"
        )
        self.secondary = User.objects.create_user(
            phone="9000000002", role=Role.SECONDARY_CONTROLLER, password="pass12"
        )

    def test_primary_creates_secondary_controller(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("controller-list"),
            {"phone": "9000000009", "name": "Secretary", "password": "pass12", "role": "secondary"},
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        u = User.objects.get(phone="9000000009")
        self.assertEqual(u.role, Role.SECONDARY_CONTROLLER)
        self.assertTrue(u.is_staff)
        self.assertTrue(u.check_password("pass12"))

    def test_secondary_cannot_manage_controllers(self):
        self.client.force_authenticate(self.secondary)
        self.assertEqual(
            self.client.get(reverse("controller-list")).status_code, status.HTTP_403_FORBIDDEN
        )

    def test_reset_controller_password(self):
        self.client.force_authenticate(self.primary)
        resp = self.client.post(
            reverse("controller-reset-password", args=[self.secondary.id]),
            {"password": "brandnew1"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.secondary.refresh_from_db()
        self.assertTrue(self.secondary.check_password("brandnew1"))

    def test_list_shows_controllers_not_customers(self):
        User.objects.create_customer(phone="9000000020", password="pass12")
        self.client.force_authenticate(self.primary)
        resp = self.client.get(reverse("controller-list"))
        phones = {c["phone"] for c in resp.data["results"]}
        self.assertIn("9000000001", phones)
        self.assertIn("9000000002", phones)
        self.assertNotIn("9000000020", phones)


class ControllerRoleChangeTests(APITestCase):
    """Handing over who is answerable.

    A Primary Controller is the only person who can allow a write-off, a
    delivery correction, a farmer or pincode removal or a charge change. The
    role therefore has to be handed over from the dashboard when someone leaves
    or goes on leave, and the office must never be able to end up with none.
    """

    def setUp(self):
        self.primary = User.objects.create_user(
            phone="9000000001", role=Role.PRIMARY_CONTROLLER, password="pass12",
            name="Officer",
        )
        self.secondary = User.objects.create_user(
            phone="9000000002", role=Role.SECONDARY_CONTROLLER, password="pass12",
            name="Assistant",
        )
        self.client.force_authenticate(self.primary)

    def _set(self, user, **body):
        return self.client.patch(reverse("controller-detail", args=[user.id]), body)

    def test_a_secondary_can_be_made_primary(self):
        resp = self._set(self.secondary, role="primary")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.secondary.refresh_from_db()
        self.assertTrue(self.secondary.is_primary_controller)

    def test_a_primary_can_step_down_once_someone_else_is_primary(self):
        self._set(self.secondary, role="primary")
        resp = self._set(self.primary, role="secondary")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.primary.refresh_from_db()
        self.assertTrue(self.primary.is_secondary_controller)

    def test_the_last_primary_cannot_step_down(self):
        """Otherwise nothing could ever be approved again, including the
        appointment of a replacement."""
        resp = self._set(self.primary, role="secondary")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.primary.refresh_from_db()
        self.assertTrue(self.primary.is_primary_controller)

    def test_the_last_primary_cannot_be_deactivated(self):
        resp = self._set(self.primary, is_active=False)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.primary.refresh_from_db()
        self.assertTrue(self.primary.is_active)

    def test_an_inactive_primary_does_not_count_as_cover(self):
        spare = User.objects.create_user(
            phone="9000000003", role=Role.PRIMARY_CONTROLLER, password="pass12"
        )
        spare.is_active = False
        spare.save(update_fields=["is_active"])
        resp = self._set(self.primary, role="secondary")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_a_secondary_cannot_promote_themselves(self):
        self.client.force_authenticate(self.secondary)
        resp = self._set(self.secondary, role="primary")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.secondary.refresh_from_db()
        self.assertTrue(self.secondary.is_secondary_controller)

    def test_a_promoted_controller_can_allow_things_at_once(self):
        """No re-login: the role is read from the database on every request."""
        self._set(self.secondary, role="primary")
        self.secondary.refresh_from_db()
        self.assertTrue(self.secondary.is_primary_controller)

    def test_deactivating_a_secondary_is_unaffected(self):
        resp = self._set(self.secondary, is_active=False)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.secondary.refresh_from_db()
        self.assertFalse(self.secondary.is_active)


class SharedDeviceLoginTests(APITestCase):
    """Signing in on a phone that is not yours.

    Sessions last a month so that nobody using the app twice a week is locked
    out of an account they cannot reset themselves. Phones here are also shared
    and borrowed, and those two facts pull in opposite directions, so the
    person signing in gets to say which situation they are in.
    """

    def setUp(self):
        self.user = User.objects.create_customer(phone="9000000004", password="pass12")
        self.url = reverse("token_obtain_pair")

    def _login(self, **extra):
        body = {"phone": "9000000004", "password": "pass12"}
        body.update(extra)
        return self.client.post(self.url, body)

    @staticmethod
    def _lifetime(resp):
        from rest_framework_simplejwt.tokens import RefreshToken

        refresh = RefreshToken(resp.data["refresh"])
        return refresh["exp"] - refresh["iat"]

    def test_an_ordinary_sign_in_lasts_the_full_time(self):
        resp = self._login()
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreater(self._lifetime(resp), 20 * 24 * 3600)

    def test_a_shared_phone_gets_a_short_session(self):
        resp = self._login(shared_device=True)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        lifetime = self._lifetime(resp)
        self.assertLess(lifetime, 24 * 3600)
        self.assertGreater(lifetime, 3600)

    def test_the_short_session_still_works_right_now(self):
        """Shorter, not broken: they came to do something."""
        resp = self._login(shared_device=True)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")
        me = self.client.get(reverse("accounts:me"))
        self.assertEqual(me.status_code, status.HTTP_200_OK)

    def test_leaving_the_box_out_altogether_is_a_normal_sign_in(self):
        """Older app builds do not send the field at all."""
        resp = self._login()
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreater(self._lifetime(resp), 20 * 24 * 3600)

    def test_a_wrong_password_is_still_refused_either_way(self):
        resp = self._login(password="nope12", shared_device=True)
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
