"""The one check every guarded action goes through.

A view about to do something irreversible describes the change once, then calls
`needs_primary_approval`. The Primary Controller gets None back and carries
straight on; anyone else gets a 202 holding the request filed on their behalf,
and the view stops there without touching anything.

Keeping the gate at the start of the normal endpoint, rather than behind a
separate "request" endpoint, means there is exactly one way to void an order or
remove a pincode. A controller cannot reach the action by another route, and the
dashboard does not have to work out in advance who is allowed to do what.

When the Primary Controller does go ahead, `record_done` writes the same row
already marked as allowed. So the approvals list is the full history of every
guarded change, not only the ones a secondary controller had to ask for.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response

from apps.notifications.services import safe_notify_approval_requested

from .models import ApprovalAction, ApprovalRequest, ApprovalStatus
from .serializers import ApprovalRequestSerializer


@dataclass(frozen=True)
class GuardedAction:
    """One irreversible change, described in full before anything is done.

    `summary` is the sentence the Primary Controller reads before deciding, so
    write it for them: "Write off order #14 (Rs 145.00)", not "void(14)".
    `payload` is whatever the action needs when it eventually runs.
    """

    action: str
    summary: str
    target_id: int | None = None
    target_label: str = ""
    reason: str = ""
    payload: dict = field(default_factory=dict)


def pending_for(action: str, target_id: int | None) -> ApprovalRequest | None:
    """An identical request already waiting, if there is one.

    Two controllers noticing the same wrong delivery on the same morning should
    put one request in front of the Primary Controller, not two.
    """
    if target_id is None:
        return None
    return ApprovalRequest.objects.filter(
        action=action, target_id=target_id, status=ApprovalStatus.PENDING
    ).first()


def _respond(approval: ApprovalRequest, detail: str) -> Response:
    return Response(
        {"detail": detail, "approval_request": ApprovalRequestSerializer(approval).data},
        status=status.HTTP_202_ACCEPTED,
    )


def needs_primary_approval(request, guarded: GuardedAction) -> Response | None:
    """None if the caller may act now; otherwise the 202 to return instead."""
    if request.user.is_primary_controller:
        return None

    existing = pending_for(guarded.action, guarded.target_id)
    if existing is not None:
        return _respond(
            existing,
            "This is already waiting for the Primary Controller to allow it.",
        )

    approval = ApprovalRequest.objects.create(
        action=guarded.action,
        target_id=guarded.target_id,
        target_label=guarded.target_label,
        summary=guarded.summary,
        reason=guarded.reason,
        payload=guarded.payload,
        requested_by=request.user,
    )
    # Told only once the request is safely saved, and never allowed to undo it:
    # a request nobody is told about is a correction that never happens.
    transaction.on_commit(lambda: safe_notify_approval_requested(approval))
    return _respond(
        approval,
        "Sent to the Primary Controller. Nothing has changed yet. "
        "It happens once they allow it.",
    )


def record_done(request, guarded: GuardedAction) -> ApprovalRequest:
    """Write the history row for a change the Primary Controller made directly."""
    now = timezone.now()
    return ApprovalRequest.objects.create(
        action=guarded.action,
        target_id=guarded.target_id,
        target_label=guarded.target_label,
        summary=guarded.summary,
        reason=guarded.reason,
        payload=guarded.payload,
        requested_by=request.user,
        status=ApprovalStatus.APPROVED,
        decided_by=request.user,
        decided_at=now,
        decision_note="Done by the Primary Controller.",
    )


__all__ = [
    "ApprovalAction",
    "GuardedAction",
    "needs_primary_approval",
    "pending_for",
    "record_done",
]
