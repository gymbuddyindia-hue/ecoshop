"""Listings API (blueprint §3, §5).

Lifecycle: farmer creates (pending) -> controller approves & prices (live) ->
soft pull (pulled). Farmers never delete or pull; they phone the controller, who
delists. There is no hard-delete path — pulled is a soft status so order and
ledger references survive.
"""

from __future__ import annotations

from django.db.models import Sum
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response

from .models import MAX_PHOTOS_PER_LISTING, Listing, ListingStatus
from .serializers import (
    ApproveSerializer,
    ListingPhotoSerializer,
    ListingSerializer,
    ListingWriteSerializer,
    PullSerializer,
)

CONTROLLER_ACTIONS = {"approve", "reject", "pull", "inventory"}
FARMER_EDITABLE_STATUSES = {
    ListingStatus.DRAFT,
    ListingStatus.PENDING,
    ListingStatus.REJECTED,
}


class ListingPermission(BasePermission):
    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if view.action == "create":
            return user.is_farmer or user.is_controller
        if view.action in CONTROLLER_ACTIONS:
            return user.is_controller
        return True

    def has_object_permission(self, request, view, obj: Listing) -> bool:
        user = request.user
        if user.is_controller:
            return True
        if request.method in SAFE_METHODS:
            # Farmers see their own; everyone else only live listings.
            if user.is_farmer:
                return obj.seller_id == user.id or obj.status == ListingStatus.LIVE
            return obj.status == ListingStatus.LIVE
        # Write: only the owning farmer, only while still editable.
        return (
            user.is_farmer
            and obj.seller_id == user.id
            and obj.status in FARMER_EDITABLE_STATUSES
        )


class ListingViewSet(viewsets.ModelViewSet):
    permission_classes = [ListingPermission]
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return ListingWriteSerializer
        return ListingSerializer

    def get_queryset(self):
        user = self.request.user
        qs = Listing.objects.select_related(
            "catalogue_item", "catalogue_item__section", "seller", "unit"
        ).prefetch_related("photos")
        if user.is_controller:
            base = qs
        elif user.is_farmer:
            base = (qs.filter(seller=user) | qs.filter(status=ListingStatus.LIVE)).distinct()
        else:  # customer: only live listings
            base = qs.filter(status=ListingStatus.LIVE)

        section = self.request.query_params.get("section")
        if section:
            base = base.filter(catalogue_item__section__slug=section)
        return base

    def perform_create(self, serializer):
        # New listings always start pending; going live is the explicit approve
        # action so there is always an audit trail.
        serializer.save(seller=self.request.user, status=ListingStatus.PENDING)

    # --- Controller lifecycle actions (§5) ---

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        listing = self.get_object()
        serializer = ApproveSerializer(data=request.data, context={"listing": listing})
        serializer.is_valid(raise_exception=True)
        listing.approved_price = serializer.validated_data["approved_price"]
        listing.status = ListingStatus.LIVE
        listing.save(update_fields=["approved_price", "status", "updated_at"])
        return Response(ListingSerializer(listing).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        listing = self.get_object()
        listing.status = ListingStatus.REJECTED
        listing.save(update_fields=["status", "updated_at"])
        return Response(ListingSerializer(listing).data)

    @action(detail=True, methods=["post"])
    def pull(self, request, pk=None):
        listing = self.get_object()
        if listing.status == ListingStatus.PULLED:
            return Response(
                {"detail": "Listing is already pulled."},
                status=status.HTTP_409_CONFLICT,
            )
        serializer = PullSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        listing.status = ListingStatus.PULLED
        listing.pull_reason = serializer.validated_data["reason"]
        listing.save(update_fields=["status", "pull_reason", "updated_at"])
        return Response(ListingSerializer(listing).data)

    @action(detail=False, methods=["get"])
    def inventory(self, request):
        """Controller-only stock rollup by catalogue item across live listings (§5)."""
        rows = (
            Listing.objects.filter(status=ListingStatus.LIVE)
            .values("catalogue_item", "catalogue_item__name_en")
            .annotate(total_stock=Sum("stock_qty"))
            .order_by("catalogue_item__name_en")
        )
        data = [
            {
                "catalogue_item": r["catalogue_item"],
                "item_name": r["catalogue_item__name_en"],
                "total_stock": r["total_stock"],
            }
            for r in rows
        ]
        return Response(data)

    # --- Photo upload (1..5 per listing) ---

    @action(detail=True, methods=["post"], url_path="photos")
    def add_photo(self, request, pk=None):
        listing = self.get_object()
        user = request.user
        if not (user.is_controller or listing.seller_id == user.id):
            raise PermissionDenied("You cannot add photos to this listing.")
        if listing.photos.count() >= MAX_PHOTOS_PER_LISTING:
            return Response(
                {"detail": f"A listing may have at most {MAX_PHOTOS_PER_LISTING} photos."},
                status=status.HTTP_409_CONFLICT,
            )
        serializer = ListingPhotoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(listing=listing)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
