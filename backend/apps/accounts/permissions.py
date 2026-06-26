"""DRF permission classes encoding the §3 permissions matrix.

These are the server-side enforcement of who may do what. Views compose them; the
matrix is never trusted to the client.
"""

from __future__ import annotations

from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsController(BasePermission):
    """Primary or Secondary controller."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_controller)


class IsPrimaryController(BasePermission):
    """Primary controller (superuser of the domain) only."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_primary_controller)


class IsCustomer(BasePermission):
    """A buyer placing orders."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_customer)


class IsControllerOrReadOnly(BasePermission):
    """Any authenticated user may read; only controllers may write."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return user.is_controller
