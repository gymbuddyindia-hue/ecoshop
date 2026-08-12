"""Catalogue API (blueprint §3).

- Sections: read-only for all authenticated users (fixed, seeded set).
- Units: controllers create/edit; only the Primary Controller may delete (§3).
- CatalogueItems: controllers create/edit; everyone authenticated may read.
"""

from __future__ import annotations

from django.db.models import ProtectedError
from rest_framework import status, viewsets
from rest_framework.response import Response

from apps.accounts.permissions import (
    IsControllerOrReadOnly,
    IsPrimaryController,
)

from .models import CatalogueItem, Section, Unit
from .serializers import (
    CatalogueItemSerializer,
    SectionSerializer,
    UnitSerializer,
)


class SectionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Section.objects.all()
    serializer_class = SectionSerializer


class UnitViewSet(viewsets.ModelViewSet):
    queryset = Unit.objects.all()
    serializer_class = UnitSerializer
    permission_classes = [IsControllerOrReadOnly]

    def get_permissions(self):
        # Delete is Primary-Controller-only (§3); all other writes are controller.
        if self.action == "destroy":
            return [IsPrimaryController()]
        return super().get_permissions()

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            # Unit is referenced by catalogue items/listings — never orphan them.
            return Response(
                {"detail": "This unit is in use and cannot be deleted. Deactivate it instead."},
                status=status.HTTP_409_CONFLICT,
            )


class CatalogueItemViewSet(viewsets.ModelViewSet):
    queryset = CatalogueItem.objects.select_related("section", "default_unit")
    serializer_class = CatalogueItemSerializer
    permission_classes = [IsControllerOrReadOnly]

    def get_queryset(self):
        qs = super().get_queryset()
        section = self.request.query_params.get("section")
        if section:
            qs = qs.filter(section__slug=section)
        return qs

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            # Listings reference the item and orders reference those listings, so
            # removing it would erase what a past sale was for. Same treatment as
            # a unit in use: refused with a reason, not a database error.
            return Response(
                {
                    "detail": "This item has been listed for sale and cannot be "
                    "deleted. Untick 'active' to take it out of use instead."
                },
                status=status.HTTP_409_CONFLICT,
            )
