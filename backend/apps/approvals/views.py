"""The approvals queue.

Every controller can see the list, because a secondary controller needs to know
whether what they asked for went through. Only the Primary Controller may allow
or refuse; the controller who made a request may withdraw their own.
"""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.permissions import IsController

from . import executors
from .models import ApprovalRequest, ApprovalStatus
from .serializers import ApprovalRequestSerializer, DecisionSerializer


class ApprovalRequestViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    serializer_class = ApprovalRequestSerializer
    permission_classes = [IsController]
    queryset = ApprovalRequest.objects.select_related("requested_by", "decided_by")

    def get_queryset(self):
        qs = super().get_queryset()
        if requested := self.request.query_params.get("status"):
            qs = qs.filter(status=requested)
        return qs

    def _decidable(self, request) -> ApprovalRequest:
        """The request being decided, or an error explaining why it cannot be."""
        approval = self.get_object()
        if not request.user.is_primary_controller:
            raise ValidationError(
                "Only the Primary Controller can allow or refuse a request."
            )
        if not approval.is_pending:
            raise ValidationError(
                f"This request was already handled ({approval.get_status_display()})."
            )
        return approval

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        """Allow a request and carry it out in the same breath.

        The change and the decision are written together, so the queue can never
        show a request as allowed while the thing it asked for did not happen.
        The one exception is a change that turns out to be impossible by now: the
        decision stands and the reason is recorded on the request.
        """
        approval = self._decidable(request)
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        outcome = ""
        try:
            with transaction.atomic():
                outcome = executors.run(approval, request.user)
        except ValidationError as exc:
            approval.apply_error = _first_message(exc)
        else:
            approval.apply_error = ""

        approval.status = ApprovalStatus.APPROVED
        approval.decided_by = request.user
        approval.decided_at = timezone.now()
        approval.decision_note = serializer.validated_data["note"]
        approval.save(
            update_fields=[
                "status",
                "decided_by",
                "decided_at",
                "decision_note",
                "apply_error",
            ]
        )

        body = {"approval_request": ApprovalRequestSerializer(approval).data}
        if approval.apply_error:
            body["detail"] = f"Allowed, but nothing changed: {approval.apply_error}"
            return Response(body, status=status.HTTP_409_CONFLICT)
        body["detail"] = outcome
        return Response(body)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        """Refuse a request. Nothing changes, and the refusal is kept on record."""
        approval = self._decidable(request)
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        approval.status = ApprovalStatus.REJECTED
        approval.decided_by = request.user
        approval.decided_at = timezone.now()
        approval.decision_note = serializer.validated_data["note"]
        approval.save(
            update_fields=["status", "decided_by", "decided_at", "decision_note"]
        )
        return Response(
            {
                "detail": "Refused. Nothing has changed.",
                "approval_request": ApprovalRequestSerializer(approval).data,
            }
        )

    @action(detail=True, methods=["post"])
    def withdraw(self, request, pk=None):
        """Take back a request you made, before it has been decided."""
        approval = self.get_object()
        if approval.requested_by_id != request.user.id:
            raise ValidationError("You can only withdraw a request you made.")
        if not approval.is_pending:
            raise ValidationError(
                f"This request was already handled ({approval.get_status_display()})."
            )
        approval.status = ApprovalStatus.WITHDRAWN
        approval.decided_at = timezone.now()
        approval.save(update_fields=["status", "decided_at"])
        return Response(
            {
                "detail": "Withdrawn.",
                "approval_request": ApprovalRequestSerializer(approval).data,
            }
        )

    @action(detail=False, methods=["get"], url_path="pending-count")
    def pending_count(self, request):
        """How many requests are waiting. The dashboard badges this."""
        waiting = ApprovalRequest.objects.filter(status=ApprovalStatus.PENDING).count()
        return Response({"pending": waiting})


def _first_message(exc: ValidationError) -> str:
    """The plainest sentence inside a DRF ValidationError."""
    detail = exc.detail
    while isinstance(detail, (list, tuple, dict)):
        values = list(detail.values()) if isinstance(detail, dict) else list(detail)
        if not values:
            return "It could not be carried out."
        detail = values[0]
    return str(detail)
