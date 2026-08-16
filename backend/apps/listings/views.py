"""Listings API (blueprint §3, §5).

Lifecycle: farmer creates (pending) -> controller approves & prices (live) ->
soft pull (pulled). Farmers never delete or pull; they phone the controller, who
delists. There is no hard-delete path — pulled is a soft status so order and
ledger references survive.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Avg, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response

from apps.approvals.gate import (
    ApprovalAction,
    GuardedAction,
    needs_primary_approval,
    record_done,
)
from apps.orders.models import OrderItem

from .exports import build_inventory_workbook
from .models import MAX_PHOTOS_PER_LISTING, Listing, ListingPhoto, ListingStatus
from .serializers import (
    ApproveSerializer,
    DeliveryOptionsSerializer,
    ListingPhotoSerializer,
    ListingSerializer,
    ListingWriteSerializer,
    PendingPhotoSerializer,
    PullSerializer,
    QuantityCheckSerializer,
)

CONTROLLER_ACTIONS = {
    "approve",
    "reject",
    "pull",
    "inventory",
    # The Excel file is the same stock figures and the same prices, so it is
    # locked to the same people as the page it comes from.
    "inventory_excel",
    "delivery_options",
    "destroy",
    "pending_photos",
    "approve_photo",
    "reject_photo",
}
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
        if view.action == "check_quantity":
            # Any shopper may ask about a listing on sale — it is a question
            # about their own basket, not a write.
            return obj.status == ListingStatus.LIVE or obj.seller_id == user.id
        if request.method in SAFE_METHODS:
            # Farmers see their own; everyone else only live listings.
            if user.is_farmer:
                return obj.seller_id == user.id or obj.status == ListingStatus.LIVE
            return obj.status == ListingStatus.LIVE
        # Adding a photo is allowed on any status the owner still controls,
        # including live listings — the photo just goes through verification
        # before customers see it (§5). This is not a general edit.
        if view.action == "add_photo":
            return user.is_farmer and obj.seller_id == user.id
        # Other writes (price / stock): only the owning farmer, only while the
        # listing is still editable.
        return (
            user.is_farmer
            and obj.seller_id == user.id
            and obj.status in FARMER_EDITABLE_STATUSES
        )


class ListingViewSet(viewsets.ModelViewSet):
    permission_classes = [ListingPermission]
    # Delete exists only for a listing nobody has bought: a farmer's mistake,
    # entered twice or against the wrong item. See destroy() for why anything
    # that has sold cannot go.
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]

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

        # ?shop=1 asks for "things I could buy", which is what the shop tab
        # shows. A farmer's own produce is excluded: they cannot buy it, and
        # offering it only to refuse at checkout would be a poor way to find
        # that out. For a customer the exclusion matches nothing and the
        # answer is unchanged.
        if self.request.query_params.get("shop") in {"1", "true"}:
            base = base.filter(status=ListingStatus.LIVE).exclude(seller=user)
            # Never offer produce from a seller who can no longer sign in.
            # Removing a farmer already pulls their listings, so this should
            # match nothing; it is here because the cost of being wrong is a
            # customer buying from someone who cannot see or deliver the order.
            base = base.filter(seller__is_active=True)
            # And never offer produce with no agreed way of reaching anyone.
            # A controller sets that per listing; until they do, it is not for
            # sale, because an order for it could not be fulfilled.
            base = base.filter(
                Q(allow_pickup_farmer=True)
                | Q(allow_pickup_office=True)
                | Q(allow_home_delivery=True)
            )

        section = self.request.query_params.get("section")
        if section:
            base = base.filter(catalogue_item__section__slug=section)
        return base

    def create(self, request, *args, **kwargs):
        # Accept the write payload, but respond with the full listing (id, status,
        # photos, ...) so strict clients (the Android app) can parse it.
        write = self.get_serializer(data=request.data)
        write.is_valid(raise_exception=True)
        self.perform_create(write)
        read = ListingSerializer(write.instance, context=self.get_serializer_context())
        return Response(read.data, status=status.HTTP_201_CREATED)

    def perform_create(self, serializer):
        user = self.request.user
        on_behalf_of = serializer.validated_data.pop("on_behalf_of", None)
        # A controller is the pricing authority, so anything they enter goes live
        # immediately at the price they set: department stock (sold as the
        # department), or a farmer's produce entered on their behalf when the
        # farmer cannot use the app (§3) — seller is the farmer, listed_by records
        # who entered it. Farmer self-listings start pending for controller review.
        if user.is_controller and serializer.validated_data.get("is_department"):
            serializer.save(
                seller=user,
                status=ListingStatus.LIVE,
                approved_price=serializer.validated_data["proposed_price"],
            )
        elif user.is_controller and on_behalf_of is not None:
            serializer.save(
                seller=on_behalf_of,
                listed_by=user,
                is_department=False,
                status=ListingStatus.LIVE,
                approved_price=serializer.validated_data["proposed_price"],
            )
        else:
            serializer.save(seller=user, status=ListingStatus.PENDING)

    @action(detail=True, methods=["post"], url_path="check-quantity")
    def check_quantity(self, request, pk=None):
        """Answer one question for a shopper: can I buy this much?

        Remaining stock is hidden from customers, so this is the only path that
        reveals the number — and only when the quantity they asked for exceeds
        what is left, which is the moment they need it (§4). Advisory only:
        checkout re-checks under a row lock, which is what actually prevents
        overselling.
        """
        listing = self.get_object()
        serializer = QuantityCheckSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        qty = serializer.validated_data["qty"]

        available = (
            listing.stock_qty if listing.status == ListingStatus.LIVE else Decimal("0")
        )
        ok = qty <= available
        # Quantities go out as strings, as everywhere else in this API — a bare
        # Decimal would render as a JSON number and break strict clients.
        data = {
            "listing": listing.id,
            "qty": str(qty),
            "ok": ok,
            "unit_name": listing.unit.name,
        }
        if not ok:
            data["available_qty"] = str(available)
        return Response(data)

    # --- Controller lifecycle actions (§5) ---

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        listing = self.get_object()
        serializer = ApproveSerializer(data=request.data, context={"listing": listing})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        listing.approved_price = data["approved_price"]
        listing.allow_pickup_farmer = data["allow_pickup_farmer"]
        listing.allow_pickup_office = data["allow_pickup_office"]
        listing.allow_home_delivery = data["allow_home_delivery"]
        listing.status = ListingStatus.LIVE
        listing.save(
            update_fields=[
                "approved_price",
                "allow_pickup_farmer",
                "allow_pickup_office",
                "allow_home_delivery",
                "status",
                "updated_at",
            ]
        )
        return Response(
            ListingSerializer(listing, context=self.get_serializer_context()).data
        )

    def destroy(self, request, *args, **kwargs):
        """Remove a listing entered by mistake.

        Only one that has never sold. A listing that has is referenced by order
        items and by immutable ledger rows, so deleting it would blow a hole in
        the order history and the payout sheet, which is the exact thing the
        ledger exists to prevent. Those are pulled from sale instead, which is
        already how the office takes produce down.

        Deleting is not reversible, so it needs the Primary Controller.
        """
        listing = self.get_object()
        label = (
            f"{listing.catalogue_item.name_en} from "
            f"{listing.seller.name or listing.seller.phone}"
        )

        if listing.order_items.exists():
            return Response(
                {
                    "detail": (
                        "This listing has been sold, so it is part of a real "
                        "order and cannot be deleted. Pull it from sale instead."
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )

        guarded = GuardedAction(
            action=ApprovalAction.LISTING_DELETE,
            target_id=listing.pk,
            target_label=label,
            summary=f"Delete the listing {label}. Nothing has been sold from it.",
        )
        if (blocked := needs_primary_approval(request, guarded)) is not None:
            return blocked

        listing.delete()
        record_done(request, guarded)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="delivery-options")
    def delivery_options(self, request, pk=None):
        """Change how an already-live listing can be handed over.

        Separate from approve because it changes on its own: a farmer rings to
        say they cannot get to town this week, and the listing goes from three
        options to one without anybody touching the price.

        Not gated on the Primary Controller. It takes nothing away from anyone
        permanently and no money moves; it is the operational fact of what is
        possible today, and the office needs to be able to say so at once.
        """
        listing = self.get_object()
        serializer = DeliveryOptionsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        for field, value in serializer.validated_data.items():
            setattr(listing, field, value)
        listing.save(
            update_fields=[
                "allow_pickup_farmer",
                "allow_pickup_office",
                "allow_home_delivery",
                "updated_at",
            ]
        )
        return Response(
            ListingSerializer(listing, context=self.get_serializer_context()).data
        )

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        listing = self.get_object()
        listing.status = ListingStatus.REJECTED
        listing.save(update_fields=["status", "updated_at"])
        return Response(
            ListingSerializer(listing, context=self.get_serializer_context()).data
        )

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
        return Response(
            ListingSerializer(listing, context=self.get_serializer_context()).data
        )

    @action(detail=False, methods=["get"])
    def inventory(self, request):
        """Controller-only stock rollup by catalogue item across live listings (§5).

        Per item: unit, total live stock, seller breakdown (who listed it, how much,
        at what price), the average listed price, and the average price the item has
        actually been sold at (from order history).
        """
        return Response(self._inventory_data())

    # No ".xlsx" in the path: the router treats a dot as a format suffix and the
    # route quietly 404s. The saved file gets its name from Content-Disposition
    # below, which is what the browser actually uses.
    @action(detail=False, methods=["get"], url_path="inventory-excel")
    def inventory_excel(self, request):
        """The same inventory as an Excel workbook, for the department's records.

        Built from `_inventory_data`, the very same figures the page renders, so
        the spreadsheet somebody files can never disagree with the screen they
        were looking at when they pressed the button.
        """
        today = timezone.localdate()
        content = build_inventory_workbook(self._inventory_data(), on=today)

        response = HttpResponse(
            content,
            content_type=(
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            ),
        )
        # Dated in the filename so a folder of these sorts itself and nobody has
        # to open one to find out when it was taken.
        filename = f"eco-shop-inventory-{today:%Y-%m-%d}.xlsx"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        response["Content-Length"] = str(len(content))
        return response

    def _inventory_data(self) -> list[dict]:
        """Live stock per catalogue item, with the seller breakdown.

        One place, two readers: the JSON the dashboard draws and the Excel file
        the office files away.
        """
        cent = Decimal("0.01")

        # Average price each item has actually sold at, across all order history.
        sold_avg = {
            row["listing__catalogue_item"]: row["avg_sold"]
            for row in OrderItem.objects.values("listing__catalogue_item").annotate(
                avg_sold=Avg("unit_price_at_purchase")
            )
        }

        live = (
            Listing.objects.filter(status=ListingStatus.LIVE)
            .select_related("catalogue_item", "catalogue_item__section", "seller", "unit")
            .order_by("catalogue_item__name_en")
        )

        items: dict[int, dict] = {}
        for listing in live:
            item = items.setdefault(
                listing.catalogue_item_id,
                {
                    "catalogue_item": listing.catalogue_item_id,
                    "item_name": listing.catalogue_item.name_en,
                    "item_name_ml": listing.catalogue_item.name_ml,
                    "section": listing.catalogue_item.section.slug,
                    "unit_name": listing.unit.name,
                    "total_stock": Decimal("0"),
                    "sellers": [],
                    "_price_sum": Decimal("0"),
                },
            )
            item["total_stock"] += listing.stock_qty
            price = listing.approved_price or Decimal("0")
            item["_price_sum"] += price
            item["sellers"].append(
                {
                    "listing_id": listing.id,
                    "seller_name": listing.seller.name or listing.seller.phone,
                    "is_department": listing.is_department,
                    "stock_qty": listing.stock_qty,
                    "price": listing.approved_price,
                    "unit_name": listing.unit.name,
                }
            )

        data = []
        for item_id, item in items.items():
            count = len(item["sellers"])
            avg_listed = (item.pop("_price_sum") / count).quantize(cent, ROUND_HALF_UP)
            avg_sold = sold_avg.get(item_id)
            item["seller_count"] = count
            item["avg_listed_price"] = avg_listed
            item["avg_sold_price"] = (
                Decimal(avg_sold).quantize(cent, ROUND_HALF_UP) if avg_sold is not None else None
            )
            data.append(item)

        return data

    @action(detail=False, methods=["get"], url_path="price-hint")
    def price_hint(self, request):
        """A pricing suggestion for an item, for the farmer's New Listing screen.

        Returns the average price other farmers currently sell it at (live,
        non-department listings) and the department's price if it lists the item.
        Purely advisory; the farmer may propose any price.
        """
        item_id = request.query_params.get("catalogue_item")
        if not item_id:
            return Response(
                {"detail": "catalogue_item is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        cent = Decimal("0.01")
        live = Listing.objects.filter(
            status=ListingStatus.LIVE, catalogue_item_id=item_id
        ).exclude(approved_price__isnull=True)

        department = (
            live.filter(is_department=True).order_by("-updated_at").first()
        )
        department_price = department.approved_price if department else None

        market_avg = live.filter(is_department=False).aggregate(
            avg=Avg("approved_price")
        )["avg"]
        market_avg = market_avg.quantize(cent, ROUND_HALF_UP) if market_avg is not None else None

        suggested = market_avg if market_avg is not None else department_price

        return Response(
            {
                "catalogue_item": int(item_id),
                "market_avg_price": market_avg,
                "department_price": department_price,
                "suggested_price": suggested,
            }
        )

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
        # Pass request context so the returned image URL is absolute (the app
        # loads it directly).
        serializer = ListingPhotoSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        # A controller's own upload is trusted. A farmer adding a photo to a
        # listing that is already live needs a verification pass before the
        # photo reaches customers; on a not-yet-live listing the photo is
        # reviewed together with the listing, so it starts approved (§5).
        needs_review = not user.is_controller and listing.status == ListingStatus.LIVE
        serializer.save(listing=listing, is_approved=not needs_review)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="pending-photos")
    def pending_photos(self, request):
        """Controller verification queue: every photo awaiting review, newest
        first, with the listing context needed to decide."""
        photos = (
            ListingPhoto.objects.filter(is_approved=False)
            .select_related("listing", "listing__catalogue_item", "listing__seller")
            .order_by("-created_at")
        )
        data = PendingPhotoSerializer(
            photos, many=True, context={"request": request}
        ).data
        return Response(data)

    @action(detail=True, methods=["post"], url_path=r"photos/(?P<photo_pk>[^/.]+)/approve")
    def approve_photo(self, request, pk=None, photo_pk=None):
        """Verify a photo so it goes live alongside the listing (§5)."""
        listing = self.get_object()
        photo = get_object_or_404(listing.photos, pk=photo_pk)
        photo.is_approved = True
        photo.save(update_fields=["is_approved"])
        return Response(
            ListingPhotoSerializer(photo, context={"request": request}).data
        )

    @action(detail=True, methods=["post"], url_path=r"photos/(?P<photo_pk>[^/.]+)/reject")
    def reject_photo(self, request, pk=None, photo_pk=None):
        """Reject an unverified photo: it is removed, never shown to customers."""
        listing = self.get_object()
        photo = get_object_or_404(listing.photos, pk=photo_pk)
        photo.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
