"""Deciding who hears about what, and writing the notifications.

Kept apart from the orders app so the order code only has to say "this
happened"; who should be told is this module's problem.

The order of events matters here. A customer's order goes to the office and to
nobody else, because the department vets every order before it becomes work for
a farmer. Only when a controller approves it does the seller hear about it. So
there are two events, with two different audiences, and a farmer is never told
about an order the office has not yet looked at.
"""

from __future__ import annotations

import logging

from apps.accounts.models import CONTROLLER_ROLES, User

from .models import Notification, NotificationKind, NotificationPreference

logger = logging.getLogger("apps.notifications")


def _money(value) -> str:
    return f"₹{value}"


def _seller_items(fulfilment) -> str:
    return ", ".join(
        f"{item.qty} {item.listing.unit.name} {item.listing.catalogue_item.name_en}"
        for item in fulfilment.items.select_related(
            "listing__catalogue_item", "listing__unit"
        )
    )


def notify_order_placed(order) -> list[Notification]:
    """Tell the office, and only the office, that an order has come in.

    Every controller sees it, whether the produce is a farmer's or the
    department's own, because the office is the one place every order is
    monitored. Sellers are told later, by notify_order_released, once a
    controller has approved it.
    """
    controller_ids = list(
        User.objects.filter(role__in=CONTROLLER_ROLES, is_active=True).values_list(
            "id", flat=True
        )
    )
    wants = NotificationPreference.wants_order_placed(controller_ids)
    customer = order.customer.name or order.customer.phone

    pending = [
        Notification(
            recipient_id=controller_id,
            kind=NotificationKind.ORDER_PLACED,
            title=f"New order #{order.id}",
            body=(
                f"{customer} ordered {_money(order.total)}. "
                "Approve it to send it to the sellers."
            ),
            order=order,
        )
        for controller_id in controller_ids
        if controller_id in wants
    ]

    if not pending:
        return []
    return Notification.objects.bulk_create(pending)


def notify_order_released(order) -> list[Notification]:
    """Tell each seller in an approved order that they have work.

    This is the first a farmer hears of the order. They are told what they have
    to prepare, not what the order came to: the total spans other farmers'
    produce and is not their business.
    """
    fulfilments = list(order.fulfilments.select_related("seller").all())
    seller_ids = [f.seller_id for f in fulfilments if f.seller.is_active]
    wants = NotificationPreference.wants_order_placed(seller_ids)

    pending: list[Notification] = []
    already: set[int] = set()

    for fulfilment in fulfilments:
        seller_id = fulfilment.seller_id
        # One notification per seller, however many lines they supply.
        if seller_id in already or seller_id not in wants:
            continue
        already.add(seller_id)
        pending.append(
            Notification(
                recipient_id=seller_id,
                kind=NotificationKind.ORDER_RELEASED,
                title=f"You have a new order (#{order.id})",
                body=f"{_seller_items(fulfilment)}. Tap to see the delivery details.",
                order=order,
            )
        )

    if not pending:
        return []
    return Notification.objects.bulk_create(pending)


def _safely(action, order, what: str) -> None:
    """Run a fan-out without ever letting it undo what it is announcing.

    Called after the transaction has committed. The order is real by then, so a
    problem here is a missed message, not a reason to fail anything: it is
    logged and swallowed.
    """
    try:
        action(order)
    except Exception:
        logger.exception("Could not create %s notifications for order id=%s", what, order.id)


def safe_notify_order_placed(order) -> None:
    _safely(notify_order_placed, order, "order-placed")


def safe_notify_order_released(order) -> None:
    _safely(notify_order_released, order, "order-released")
