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


class CanPlaceOrders(BasePermission):
    """Anyone who is allowed to buy: a customer or a farmer.

    Farmers shop on the same terms as customers. A farmer is a resident of the
    village before they are a seller, and refusing to sell them a neighbour's
    vegetables because they happen to list their own would be strange.

    Controllers are deliberately excluded. The office is the party that approves
    orders, confirms payment and pays out, so letting a controller also be a
    buyer would put the same person on both sides of the money.
    """

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user and user.is_authenticated and (user.is_customer or user.is_farmer)
        )


class IsControllerOrReadOnly(BasePermission):
    """Any authenticated user may read; only controllers may write."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return user.is_controller
