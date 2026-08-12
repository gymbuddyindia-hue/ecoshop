"""Deciding who hears about what, and writing the notifications.

Kept apart from the orders app so the checkout path only has to say "this
happened"; who should be told is this module's problem.
"""

from __future__ import annotations

import logging

from apps.accounts.models import CONTROLLER_ROLES, User

from .models import Notification, NotificationKind, NotificationPreference

logger = logging.getLogger("apps.notifications")


def _money(value) -> str:
    return f"₹{value}"


def notify_order_placed(order) -> list[Notification]:
    """Tell the office, and each farmer with produce in the order.

    Controllers monitor every order, so they all hear about it. A seller hears
    only about their own slice, and is told what they have to prepare rather
    than the order total, which is not their business.

    A user is notified once per order at most. A controller selling department
    stock is both audiences; they get the controller message, which describes
    the whole order rather than one slice of it.
    """
    fulfilments = list(order.fulfilments.select_related("seller").all())

    controller_ids = list(
        User.objects.filter(role__in=CONTROLLER_ROLES, is_active=True).values_list(
            "id", flat=True
        )
    )
    seller_ids = [f.seller_id for f in fulfilments if f.seller.is_active]

    wants = NotificationPreference.wants_order_placed(
        list({*controller_ids, *seller_ids})
    )

    customer = order.customer.name or order.customer.phone
    pending: list[Notification] = []
    already: set[int] = set()

    for controller_id in controller_ids:
        if controller_id not in wants:
            continue
        already.add(controller_id)
        pending.append(
            Notification(
                recipient_id=controller_id,
                kind=NotificationKind.ORDER_PLACED,
                title=f"New order #{order.id}",
                body=f"{customer} ordered {_money(order.total)}. Tap to open the order.",
                order=order,
            )
        )

    for fulfilment in fulfilments:
        seller_id = fulfilment.seller_id
        if seller_id in already or seller_id not in wants:
            continue
        already.add(seller_id)
        items = ", ".join(
            f"{item.qty} {item.listing.unit.name} {item.listing.catalogue_item.name_en}"
            for item in fulfilment.items.select_related(
                "listing__catalogue_item", "listing__unit"
            )
        )
        pending.append(
            Notification(
                recipient_id=seller_id,
                kind=NotificationKind.ORDER_PLACED,
                title=f"You have a new order (#{order.id})",
                body=f"{items}. Tap to see the delivery details.",
                order=order,
            )
        )

    if not pending:
        return []
    return Notification.objects.bulk_create(pending)


def safe_notify_order_placed(order) -> None:
    """Fan out, but never at the cost of the order.

    Called after the checkout transaction has committed. The sale is real and
    paid for by this point, so a problem here is a missed message, not a reason
    to fail anything: it is logged and swallowed.
    """
    try:
        notify_order_placed(order)
    except Exception:
        logger.exception("Could not create notifications for order id=%s", order.id)
