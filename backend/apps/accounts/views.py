"""Auth views: customer signup and the current-user endpoint.

Login itself is the JWT token endpoint in config/urls.py (phone + password).
"""

from __future__ import annotations

import logging

from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from apps.approvals.gate import (
    ApprovalAction,
    GuardedAction,
    needs_primary_approval,
    record_done,
)

from .models import CONTROLLER_ROLES, Role, User
from .permissions import IsController, IsPrimaryController
from .services import deactivate_farmer
from .sessions import revoke_all_sessions
from .serializers import (
    ChangePasswordSerializer,
    ControllerSerializer,
    ControllerWriteSerializer,
    CustomerSignupSerializer,
    FarmerSerializer,
    FarmerWriteSerializer,
    ProfileUpdateSerializer,
    SetPasswordSerializer,
    SharedDeviceTokenSerializer,
    UserSerializer,
)
from .validators import normalize_phone

logger = logging.getLogger("apps.accounts.auth")

# One generic message for every login failure — wrong number, wrong password,
# AND lockout all read identically, so a caller can't probe which it was.
GENERIC_LOGIN_ERROR = "Incorrect mobile number or password."

LOCKOUT_MAX_FAILURES = 5
LOCKOUT_SECONDS = 15 * 60


# What counts as "a farmer's details" for the purposes of needing the Primary
# Controller. is_test_account is left out on purpose: it only decides whether an
# account's orders reach the money reports, it is reversible, and the office
# flips it while trying the app out.
FARMER_DETAIL_FIELDS = ("name", "phone", "pickup_address", "pickup_pincode")


def _farmer_detail_changes(farmer, validated: dict) -> dict:
    """The detail fields this edit actually changes, if any."""
    return {
        field: validated[field]
        for field in FARMER_DETAIL_FIELDS
        if field in validated and validated[field] != getattr(farmer, field)
    }


def _describe_farmer_changes(farmer, changes: dict) -> str:
    """One sentence for the approvals queue, leading with the serious part."""
    who = farmer.name or farmer.phone
    parts = []
    if "phone" in changes:
        parts.append(
            f"mobile number from {farmer.phone} to {changes['phone']}, which is "
            "their login, so they will be signed out and must use the new number"
        )
    if "name" in changes:
        parts.append(f"name to '{changes['name']}'")
    if "pickup_address" in changes:
        parts.append(f"pickup address to '{changes['pickup_address']}'")
    if "pickup_pincode" in changes:
        parts.append(
            f"pickup pincode to {changes['pickup_pincode']}, which changes what "
            "delivery costs on their produce"
        )
    return f"Change {who}: " + "; ".join(parts) + "."


def _reads_as_false(value) -> bool:
    """Whether a request field means "off".

    A JSON body sends a real boolean; an HTML form sends the string "false".
    Both have to be read the same way, or a farmer would be removed without the
    Primary Controller ever being asked.
    """
    if isinstance(value, str):
        return value.strip().lower() in {"false", "0"}
    return value is False or value == 0


def _mask(phone: str) -> str:
    """Log-safe form of a phone number (keeps last 4 digits)."""
    return f"***{phone[-4:]}" if len(phone) >= 4 else "***"


class ThrottledTokenObtainPairView(TokenObtainPairView):
    """Login (phone + password), hardened against brute force:

    - Per-client rate limit (scope "login", default 10/min).
    - Account lockout: 5 consecutive failures locks the account for 15 minutes.
      Counters live in Django's cache (point the default cache at Redis for
      multi-worker deploys so counts are shared).
    - Uniform response: bad number, bad password, and lockout all return the
      same generic message — nothing to enumerate.
    - Failures are logged (masked phone) for monitoring.
    """

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"
    # Lets the person signing in say the phone is not theirs, which shortens
    # the session to a few hours instead of a month.
    serializer_class = SharedDeviceTokenSerializer

    @staticmethod
    def _login_key(request) -> str | None:
        try:
            return "login-fail:" + normalize_phone(str(request.data.get("phone", "")))
        except DjangoValidationError:
            return None  # unparseable phone can't map to an account; no lockout state

    def post(self, request, *args, **kwargs):
        key = self._login_key(request)

        if key and cache.get(key + ":locked"):
            logger.warning("login blocked (locked out) phone=%s", _mask(key))
            return Response({"detail": GENERIC_LOGIN_ERROR}, status=status.HTTP_401_UNAUTHORIZED)

        try:
            response = super().post(request, *args, **kwargs)
        except AuthenticationFailed:
            if key:
                failures = (cache.get(key) or 0) + 1
                cache.set(key, failures, timeout=LOCKOUT_SECONDS)
                if failures >= LOCKOUT_MAX_FAILURES:
                    cache.set(key + ":locked", True, timeout=LOCKOUT_SECONDS)
                    cache.delete(key)
                    logger.warning(
                        "login lockout engaged phone=%s failures=%d", _mask(key), failures
                    )
                else:
                    logger.info("login failed phone=%s failures=%d", _mask(key), failures)
            return Response({"detail": GENERIC_LOGIN_ERROR}, status=status.HTTP_401_UNAUTHORIZED)

        if key:  # success clears the consecutive-failure count
            cache.delete(key)
        return response


class CustomerSignupView(generics.CreateAPIView):
    """Public endpoint: anyone can register as a customer (mobile + password).

    Validation failures are logged server-side for monitoring; the response
    carries the serializer's message (which never confirms account existence).
    """

    serializer_class = CustomerSignupSerializer
    permission_classes = [permissions.AllowAny]
    # Anonymous account creation is throttled (default 5/hour per client) so a
    # bot can't spam accounts that place fake COD orders.
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "signup"

    def create(self, request, *args, **kwargs):
        try:
            return super().create(request, *args, **kwargs)
        except ValidationError as exc:
            logger.info("signup validation failed fields=%s", sorted(exc.detail.keys())
                        if isinstance(exc.detail, dict) else "non_field")
            raise


class FarmerViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Controllers add and manage farmer accounts (§3). No delete: farmers are
    deactivated (is_active=False), never removed, so their listings/orders survive.

    That deactivation is what the office calls removing a farmer, and it takes
    away someone's living, so only the Primary Controller can complete it.
    Another controller's click is filed as a request for them to allow. Adding a
    farmer, correcting a name or address, and putting a farmer back stay
    immediate."""

    permission_classes = [IsController]
    http_method_names = ["get", "post", "patch", "head", "options"]
    queryset = User.objects.filter(role=Role.FARMER).order_by("name", "phone")

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return FarmerWriteSerializer
        return FarmerSerializer

    def update(self, request, *args, **kwargs):
        farmer = self.get_object()
        who = farmer.name or farmer.phone
        removing = _reads_as_false(request.data.get("is_active")) and farmer.is_active

        if not removing:
            # Correcting a farmer's details. Their name is on every order and
            # their mobile number IS their login, so this is not a free edit:
            # it needs the Primary Controller like every other change that
            # rewrites a record.
            serializer = self.get_serializer(
                farmer, data=request.data, partial=kwargs.get("partial", False)
            )
            serializer.is_valid(raise_exception=True)
            changes = _farmer_detail_changes(farmer, serializer.validated_data)
            if not changes:
                return super().update(request, *args, **kwargs)

            guarded = GuardedAction(
                action=ApprovalAction.FARMER_UPDATE,
                target_id=farmer.pk,
                target_label=who,
                summary=_describe_farmer_changes(farmer, changes),
                payload=changes,
            )
            if (blocked := needs_primary_approval(request, guarded)) is not None:
                return blocked

            self.perform_update(serializer)
            if "phone" in changes:
                # Their login just changed. Leaving the old session alive lets
                # them keep working while believing the old number still signs
                # them in, and they find out at the worst possible moment.
                revoke_all_sessions(farmer)
            record_done(request, guarded)
            return Response(FarmerSerializer(farmer).data)

        guarded = GuardedAction(
            action=ApprovalAction.FARMER_DEACTIVATE,
            target_id=farmer.pk,
            target_label=who,
            summary=(
                f"Remove the farmer {who} ({farmer.phone}). They can no longer "
                "sign in, and their listings stop being sold."
            ),
        )
        if (blocked := needs_primary_approval(request, guarded)) is not None:
            return blocked

        deactivate_farmer(farmer)
        record_done(request, guarded)
        return Response(FarmerSerializer(farmer).data)

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        farmer = self.get_object()
        serializer = SetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        farmer.set_password(serializer.validated_data["password"])
        farmer.save(update_fields=["password"])
        # The old password is now assumed compromised: sign out every device.
        revoke_all_sessions(farmer)
        return Response({"detail": "Password updated."})


class ControllerViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """The primary controller manages controller accounts: add a secondary (or
    primary) controller, rename, deactivate, or reset a password. Primary-only,
    since controllers are the domain's trusted operators (§3). No delete:
    controllers are deactivated so their audit trail survives."""

    permission_classes = [IsPrimaryController]
    http_method_names = ["get", "post", "patch", "head", "options"]
    queryset = User.objects.filter(role__in=CONTROLLER_ROLES).order_by("role", "name", "phone")

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return ControllerWriteSerializer
        return ControllerSerializer

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        controller = self.get_object()
        serializer = SetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        controller.set_password(serializer.validated_data["password"])
        controller.save(update_fields=["password"])
        # The old password is now assumed compromised: sign out every device.
        revoke_all_sessions(controller)
        return Response({"detail": "Password updated."})


class CustomerViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Controllers look up customer accounts (by phone/name) to help with a
    forgotten password (department-assisted reset, no OTP) or to deactivate an
    account. Customers self-register, so there is no create here and no delete."""

    permission_classes = [IsController]
    # POST is only for the reset-password action; there is no create route here.
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = User.objects.filter(role=Role.CUSTOMER).order_by("-created_at")
        query = self.request.query_params.get("q")
        if query:
            qs = qs.filter(Q(phone__icontains=query) | Q(name__icontains=query))
        return qs

    def get_serializer_class(self):
        if self.action in {"update", "partial_update"}:
            return FarmerWriteSerializer
        return FarmerSerializer

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        customer = self.get_object()
        serializer = SetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        customer.set_password(serializer.validated_data["password"])
        customer.save(update_fields=["password"])
        # The old password is now assumed compromised: sign out every device.
        revoke_all_sessions(customer)
        return Response({"detail": "Password updated."})


class MeView(generics.RetrieveUpdateAPIView):
    """The authenticated user's own profile.

    GET returns it; PATCH lets them correct their name from the account screen.
    The mobile number is not editable here (see ProfileUpdateSerializer).
    """

    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_serializer_class(self):
        return ProfileUpdateSerializer if self.request.method == "PATCH" else UserSerializer

    def get_object(self):
        return self.request.user


class ChangePasswordView(generics.GenericAPIView):
    """A user changing their own password.

    Every other device is signed out, because from here we must assume the old
    password may be known to someone else. This device is kept signed in: a fresh
    token pair is minted after the revocation, so the person who just proved they
    know the current password is not the one thrown out.
    """

    serializer_class = ChangePasswordSerializer
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        revoke_all_sessions(user)
        logger.info("password changed by user id=%s role=%s", user.id, user.role)

        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "detail": "Password updated. Other devices have been signed out.",
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            }
        )
