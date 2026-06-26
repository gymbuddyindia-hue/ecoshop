"""Auth views: customer signup and the current-user endpoint.

Login itself is the JWT token endpoint in config/urls.py (phone + password).
"""

from __future__ import annotations

from rest_framework import generics, permissions
from rest_framework.response import Response

from .serializers import CustomerSignupSerializer, UserSerializer


class CustomerSignupView(generics.CreateAPIView):
    """Public endpoint: anyone can register as a customer (mobile + password)."""

    serializer_class = CustomerSignupSerializer
    permission_classes = [permissions.AllowAny]


class MeView(generics.RetrieveAPIView):
    """Return the authenticated user's own profile."""

    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user
