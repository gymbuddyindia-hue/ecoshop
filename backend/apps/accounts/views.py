"""Auth views: customer signup and the current-user endpoint.

Login itself is the JWT token endpoint in config/urls.py (phone + password).
"""

from __future__ import annotations

from django.db.models import Q
from rest_framework import generics, mixins, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import Role, User
from .permissions import IsController
from .serializers import (
    CustomerSignupSerializer,
    FarmerSerializer,
    FarmerWriteSerializer,
    SetPasswordSerializer,
    UserSerializer,
)


class ThrottledTokenObtainPairView(TokenObtainPairView):
    """Login (phone + password) with a per-client rate limit, so a stolen or
    guessed number can't be brute-forced against short numeric PINs."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"


class CustomerSignupView(generics.CreateAPIView):
    """Public endpoint: anyone can register as a customer (mobile + password)."""

    serializer_class = CustomerSignupSerializer
    permission_classes = [permissions.AllowAny]


class FarmerViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Controllers add and manage farmer accounts (§3). No delete: farmers are
    deactivated (is_active=False), never removed, so their listings/orders survive."""

    permission_classes = [IsController]
    http_method_names = ["get", "post", "patch", "head", "options"]
    queryset = User.objects.filter(role=Role.FARMER).order_by("name", "phone")

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return FarmerWriteSerializer
        return FarmerSerializer

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        farmer = self.get_object()
        serializer = SetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        farmer.set_password(serializer.validated_data["password"])
        farmer.save(update_fields=["password"])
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
        return Response({"detail": "Password updated."})


class MeView(generics.RetrieveAPIView):
    """Return the authenticated user's own profile."""

    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user
