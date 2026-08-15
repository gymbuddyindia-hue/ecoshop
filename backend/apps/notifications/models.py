"""In-app notifications and the per-user switch that controls them.

A notification is a durable record, not a transient popup: the office may be
away from the dashboard when an order arrives, and a farmer may not open the app
until the evening. Each row is addressed to exactly one recipient and stays
until they have seen it.

The order link is declared as a string ("orders.Order") on purpose. The orders
app calls into this one to fan out notifications, so importing orders here would
close the loop.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models


class NotificationKind(models.TextChoices):
    # A customer placed an order. Goes to the office only: they vet it first.
    ORDER_PLACED = "order_placed", "New order"
    # The office approved an order, so its sellers may now see and deliver it.
    ORDER_RELEASED = "order_released", "Order approved for you"
    # A controller has asked for a change only the Primary Controller can
    # allow. Goes to the Primary Controllers and to nobody else.
    APPROVAL_REQUESTED = "approval_requested", "A change needs your approval"


class Notification(models.Model):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    kind = models.CharField(max_length=32, choices=NotificationKind.choices)
    title = models.CharField(max_length=120)
    body = models.CharField(max_length=300)
    # What the notification is about, so the app can open straight to it. Kept
    # nullable and SET_NULL: losing the target must never delete the record of
    # having been told.
    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
    )
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            # The two queries this table serves: a recipient's list, and their
            # unread count, which every open app polls.
            models.Index(fields=["recipient", "-created_at"]),
            models.Index(fields=["recipient", "read_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} for {self.recipient_id}"

    @property
    def is_read(self) -> bool:
        return self.read_at is not None


class NotificationPreference(models.Model):
    """One row per user: what they want to be told about.

    Everything defaults to on. A farmer who never opens settings still hears
    about their own sales, which is the behaviour that matters most; anyone who
    finds it noisy can turn it off.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preference",
    )
    # Covers both order events. For a controller that is an order arriving; for
    # a farmer it is an order being approved, which is the first they hear of
    # it. Either way it is the same question to the person setting it: do you
    # want to be told about new orders?
    order_placed = models.BooleanField(
        "Tell me when an order is placed",
        default=True,
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Notification settings for {self.user_id}"

    @classmethod
    def for_user(cls, user) -> "NotificationPreference":
        """The user's settings, created with the defaults on first use."""
        preference, _ = cls.objects.get_or_create(user=user)
        return preference

    @classmethod
    def wants_order_placed(cls, user_ids: list[int]) -> set[int]:
        """Which of these users want new-order notifications.

        Users with no preference row have never changed anything, so they get
        the default (on). Answered in one query rather than per user, because
        every order asks about every controller.
        """
        opted_out = set(
            cls.objects.filter(user_id__in=user_ids, order_placed=False).values_list(
                "user_id", flat=True
            )
        )
        return {user_id for user_id in user_ids if user_id not in opted_out}
