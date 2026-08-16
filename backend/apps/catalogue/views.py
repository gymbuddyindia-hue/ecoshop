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
from apps.approvals.gate import (
    ApprovalAction,
    GuardedAction,
    needs_primary_approval,
    record_done,
)

from .models import CatalogueItem, Section, Unit
from .serializers import (
    CatalogueItemSerializer,
    SectionSerializer,
    UnitSerializer,
)


# What an edit may change on a catalogue item, stored on a pending request so
# it applies unchanged whenever the Primary Controller gets to it.
CATALOGUE_FIELDS = ("name_en", "name_ml", "is_active")


def _catalogue_payload(validated: dict) -> dict:
    payload = {f: validated[f] for f in CATALOGUE_FIELDS if f in validated}
    # Related objects are stored by id: the request is plain JSON and has to
    # survive sitting in the database until somebody looks at it.
    if "section" in validated:
        payload["section"] = validated["section"].pk
    if "default_unit" in validated:
        payload["default_unit"] = validated["default_unit"].pk
    return payload


def _describe_catalogue_change(item, validated: dict) -> str:
    """One sentence naming what actually changes, for the approvals queue."""
    parts = []
    if "name_en" in validated and validated["name_en"] != item.name_en:
        parts.append(f"English name to '{validated['name_en']}'")
    if "name_ml" in validated and validated["name_ml"] != item.name_ml:
        parts.append(f"Malayalam name to '{validated['name_ml']}'")
    if "section" in validated and validated["section"].pk != item.section_id:
        parts.append(f"section to {validated['section'].name_en}")
    if "default_unit" in validated and validated["default_unit"].pk != item.default_unit_id:
        parts.append(f"unit to {validated['default_unit'].name}")
    if "is_active" in validated and validated["is_active"] != item.is_active:
        parts.append("in use" if validated["is_active"] else "out of use")
    changes = ", ".join(parts) if parts else "no visible change"
    return f"Change the catalogue item '{item.name_en}': {changes}."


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

    def update(self, request, *args, **kwargs):
        """Correct a catalogue item.

        The catalogue is what every listing and every past order is named
        after, so renaming an item rewrites what those sales appear to have
        been for. That is not a thing to do quietly, so it needs the Primary
        Controller and another controller's edit is filed for them.
        """
        item = self.get_object()
        serializer = self.get_serializer(
            item, data=request.data, partial=kwargs.get("partial", False)
        )
        serializer.is_valid(raise_exception=True)

        guarded = GuardedAction(
            action=ApprovalAction.CATALOGUE_UPDATE,
            target_id=item.pk,
            target_label=item.name_en,
            summary=_describe_catalogue_change(item, serializer.validated_data),
            payload=_catalogue_payload(serializer.validated_data),
        )
        if (blocked := needs_primary_approval(request, guarded)) is not None:
            return blocked

        self.perform_update(serializer)
        record_done(request, guarded)
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        """Remove a catalogue item.

        An item nobody has ever listed is deleted outright. One that has been
        listed is hidden instead: listings reference it and orders reference
        those listings, so removing it would erase what a past sale was for.
        Hiding stops it being listed again and leaves the history readable.

        Either way it needs the Primary Controller, because either way the shop
        loses something.
        """
        item = self.get_object()
        in_use = item.listings.exists()

        guarded = GuardedAction(
            action=ApprovalAction.CATALOGUE_DELETE,
            target_id=item.pk,
            target_label=item.name_en,
            summary=(
                f"Hide the catalogue item '{item.name_en}'. It has been listed "
                "before, so it is kept for the history and can no longer be "
                "listed again."
                if in_use
                else f"Delete the catalogue item '{item.name_en}'. It has never "
                "been listed."
            ),
        )
        if (blocked := needs_primary_approval(request, guarded)) is not None:
            return blocked

        if in_use:
            item.is_active = False
            item.save(update_fields=["is_active"])
            record_done(request, guarded)
            return Response(
                {
                    "detail": (
                        f"'{item.name_en}' has been listed before, so it is hidden "
                        "rather than deleted. It can no longer be listed, and past "
                        "orders still read correctly."
                    )
                },
                status=status.HTTP_200_OK,
            )

        try:
            item.delete()
        except ProtectedError:
            return Response(
                {
                    "detail": "This item is still referenced and cannot be "
                    "deleted. Untick 'active' to take it out of use instead."
                },
                status=status.HTTP_409_CONFLICT,
            )
        record_done(request, guarded)
        return Response(status=status.HTTP_204_NO_CONTENT)
