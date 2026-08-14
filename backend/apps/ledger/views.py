"""Ledger API (blueprint §7, §8).

- CommissionRatio: controllers read; only the Primary Controller may add a new
  effective-dated ratio (the change is versioned, never an edit).
- LedgerEntry: controllers read a filterable report; no write path exists.
  Export to CSV, a farmer payout sheet, and a hash-chain integrity check.
"""

from __future__ import annotations

import csv
from decimal import Decimal

from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsController, IsPrimaryController

from .models import CommissionRatio, LedgerEntry
from .serializers import CommissionRatioSerializer, LedgerEntrySerializer
from .services import get_effective_ratio, verify_chain


class CommissionRatioViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = CommissionRatio.objects.select_related("set_by")
    serializer_class = CommissionRatioSerializer

    def get_permissions(self):
        # Changing the ratio is Primary-only with a double warning in the UI (§7).
        if self.action == "create":
            return [IsPrimaryController()]
        return [IsController()]

    def perform_create(self, serializer):
        serializer.save(
            set_by=self.request.user,
            effective_from=serializer.validated_data.get("effective_from")
            or timezone.now(),
        )

    @action(detail=False, methods=["get"])
    def current(self, request):
        ratio = get_effective_ratio(timezone.now())
        if ratio is None:
            return Response({"detail": "No commission ratio is in effect."}, status=404)
        return Response(CommissionRatioSerializer(ratio).data)


class LedgerEntryViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Read-only, filterable financial report. No create/update/delete (§8)."""

    serializer_class = LedgerEntrySerializer
    permission_classes = [IsController]

    def get_queryset(self):
        qs = (
            LedgerEntry.objects.select_related(
                "seller", "listing__catalogue_item__section"
            )
            # The report, the CSV and the payout sheet all read this queryset, so
            # excluding written-off and test orders once covers every place the
            # department looks at money. The rows themselves stay: the ledger is
            # a tamper-evident record and nothing is ever removed from it. This
            # also catches anything booked before an order was flagged, since the
            # flags live on the order, not on the immutable row.
            .exclude(order__is_void=True)
            .exclude(order__is_test=True)
            .order_by("id")
        )
        params = self.request.query_params
        if date_from := params.get("date_from"):
            qs = qs.filter(timestamp__date__gte=date_from)
        if date_to := params.get("date_to"):
            qs = qs.filter(timestamp__date__lte=date_to)
        if section := params.get("section"):
            qs = qs.filter(listing__catalogue_item__section__slug=section)
        if seller := params.get("seller"):
            qs = qs.filter(seller_id=seller)
        if payment_mode := params.get("payment_mode"):
            qs = qs.filter(payment_mode=payment_mode)
        return qs

    def list(self, request, *args, **kwargs):
        qs = self.filter_queryset(self.get_queryset())
        totals = qs.aggregate(
            gross=Sum("gross_amount"),
            department=Sum("department_share"),
            farmer=Sum("farmer_share"),
        )
        serializer = self.get_serializer(qs, many=True)
        return Response(
            {
                "count": qs.count(),
                "totals": {
                    "gross": totals["gross"] or Decimal("0.00"),
                    "department": totals["department"] or Decimal("0.00"),
                    "farmer": totals["farmer"] or Decimal("0.00"),
                },
                "entries": serializer.data,
            }
        )

    @action(detail=False, methods=["get"])
    def export(self, request):
        """CSV export — read-only download (§8)."""
        qs = self.get_queryset()
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="ledger.csv"'
        writer = csv.writer(response)
        writer.writerow(
            [
                "id", "timestamp", "order", "seller", "gross_amount",
                "department_share", "farmer_share", "payment_mode",
                "payment_ref", "ratio_version", "row_hash",
            ]
        )
        for e in qs:
            writer.writerow(
                [
                    e.id, e.timestamp.isoformat(), e.order_id,
                    e.seller.name or e.seller.phone, e.gross_amount,
                    e.department_share, e.farmer_share, e.payment_mode,
                    e.payment_ref, e.ratio_version_id, e.row_hash,
                ]
            )
        return response

    @action(detail=False, methods=["get"])
    def payout(self, request):
        """Each farmer's share owed for the filtered period — the payout sheet (§8)."""
        qs = self.get_queryset().filter(farmer_share__gt=0)
        rows = (
            qs.values("seller", "seller__name", "seller__phone")
            .annotate(total_owed=Sum("farmer_share"))
            .order_by("seller__name")
        )
        data = [
            {
                "seller": r["seller"],
                "seller_name": r["seller__name"],
                "seller_phone": r["seller__phone"],
                "total_owed": r["total_owed"],
            }
            for r in rows
        ]
        return Response(data)

    @action(detail=False, methods=["get"])
    def verify(self, request):
        """Walk the hash chain and report tamper status (§8)."""
        return Response(verify_chain())
