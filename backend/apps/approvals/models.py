"""Actions a secondary controller may start but only the Primary Controller may
finish.

A handful of things in Eco-Shop cannot be taken back once done: writing an order
off after the money was confirmed, undoing a delivery, removing a farmer,
removing a delivery pincode, or changing what a delivery costs. Any controller
may still ask for these, but the office wanted one person answerable for them,
so a secondary controller's click becomes a request and the Primary Controller
decides.

The request stores what to do (action + target + payload) rather than doing it,
so nothing changes in the system until the decision is made. Requests are kept
after they are decided: who asked, who allowed it, and when, is the record the
department needs when someone later asks why an order disappeared from a report.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models


class ApprovalAction(models.TextChoices):
    """Everything that needs the Primary Controller's word.

    The value is stored in the database, so these strings are permanent. The
    label is what a controller reads in the approvals list.
    """

    ORDER_VOID = "order_void", "Write off an order"
    ORDER_UNDO_DELIVERY = "order_undo_delivery", "Undo a delivery"
    FARMER_DEACTIVATE = "farmer_deactivate", "Remove a farmer"
    AREA_DELETE = "area_delete", "Remove a delivery pincode"
    AREA_CHARGES = "area_charges", "Change a pincode's delivery charges"
    BAND_CREATE = "band_create", "Add a distance charge"
    BAND_UPDATE = "band_update", "Change a distance charge"
    BAND_DELETE = "band_delete", "Remove a distance charge"
    PAYOUT_CANCEL = "payout_cancel", "Cancel a record of paying a farmer"
    LISTING_DELETE = "listing_delete", "Delete a listing"
    CATALOGUE_UPDATE = "catalogue_update", "Change a catalogue item"
    CATALOGUE_DELETE = "catalogue_delete", "Remove a catalogue item"
    FARMER_UPDATE = "farmer_update", "Change a farmer's details"


class ApprovalStatus(models.TextChoices):
    PENDING = "pending", "Waiting for the Primary Controller"
    APPROVED = "approved", "Allowed"
    REJECTED = "rejected", "Refused"
    # Withdrawn by the controller who asked, before a decision was made.
    WITHDRAWN = "withdrawn", "Withdrawn"


class ApprovalRequest(models.Model):
    action = models.CharField(max_length=32, choices=ApprovalAction.choices)

    # Which row the action is about. A plain integer, not a foreign key: the
    # targets live in four different tables, and a request must survive its
    # target being removed (removal is often the very thing being asked for).
    # Null for an action that creates something new.
    target_id = models.PositiveIntegerField(null=True, blank=True)
    # What the target was called when the request was made, written down so the
    # approvals list still reads sensibly after the target is gone.
    target_label = models.CharField(max_length=150, blank=True)

    # One plain sentence describing the change, written when the request is
    # made. This is what the Primary Controller actually reads before deciding.
    summary = models.CharField(max_length=300)
    # Why the requester wants it. Required for the order actions, where the
    # department has to be able to explain a write-off later.
    reason = models.TextField(blank=True)
    # The values to apply when it is allowed (for example the new charges).
    # Empty for actions that carry no data, such as removing a pincode.
    payload = models.JSONField(default=dict, blank=True)

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="approval_requests_made",
    )
    requested_at = models.DateTimeField(auto_now_add=True)

    status = models.CharField(
        max_length=12, choices=ApprovalStatus.choices, default=ApprovalStatus.PENDING
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approval_requests_decided",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField(max_length=300, blank=True)

    # Filled in when an allowed request fails to apply: the target was removed
    # in the meantime, or the order had already been written off. The request is
    # still marked approved, because the Primary Controller did allow it; this
    # says what stopped it, so nobody is left wondering why nothing happened.
    apply_error = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-requested_at"]
        indexes = [
            models.Index(fields=["status", "-requested_at"]),
            models.Index(fields=["action", "target_id"]),
        ]

    def __str__(self) -> str:
        return f"{self.get_action_display()}: {self.target_label or self.target_id}"

    @property
    def is_pending(self) -> bool:
        return self.status == ApprovalStatus.PENDING
