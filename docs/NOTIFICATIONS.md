# Notifications

## What happens today

When a customer places an order:

- **Every controller** is told: "New order #12. Asha ordered ₹340.00."
- **Each farmer with produce in that order** is told, and only about their own
  part: "You have a new order (#12). 2.00 Kg Tomato."

Both can turn it off. Controllers use the switch inside the bell panel on the
dashboard; farmers use the Notifications card in Account. Off means no
notification is created at all for that person, not a hidden badge.

A customer is not notified about their own order. They just placed it, and the
confirmation screen already told them.

## How it is delivered

The apps **poll**: every 30 seconds they ask for an unread count, and again the
moment the window regains focus. The dashboard keeps polling while its tab sits
in the background, because the office leaves it open behind other windows and a
badge that only woke on click would be no better than opening the Orders page.

Notifications are **database rows**, not transient popups. The office may be
away from the desk and a farmer may not open the app until evening; the record
waits for them and is marked read when they open it.

### What this does not do

A notification only reaches someone **while the app is open**. If a farmer's
phone is in their pocket with the app closed, they see the count next time they
open it, not a moment sooner.

Closing that gap needs **Web Push**, which is a bigger piece of work and is not
built:

- A VAPID key pair, generated once and set on Render as environment variables.
- `pywebpush` in requirements, a `PushSubscription` model, and a subscribe
  endpoint.
- A `push` handler in `backend/templates/sw.js` (the service worker already
  exists and is registered).
- On iPhone it only works for a PWA added to the home screen, on iOS 16.4 or
  newer. Android Chrome is fine.

The polling above stays useful either way: it is what keeps the badge honest
while someone is looking at the app, and it is the fallback when a browser
refuses push permission.

## Where the pieces are

| Piece | File |
|---|---|
| Models (`Notification`, `NotificationPreference`) | `backend/apps/notifications/models.py` |
| Who gets told, and the wording | `backend/apps/notifications/services.py` |
| API (list, unread count, mark read, preferences) | `backend/apps/notifications/views.py` |
| Raised from checkout | `backend/apps/orders/services.py`, at the end of `create_order` |
| Bell, panel, banner | `dashboard/src/components/NotificationBell.tsx` |
| Polling and preference hooks | `dashboard/src/lib/notifications.ts` |
| Farmer's switch | `dashboard/src/account/NotificationSettings.tsx` |

## Two rules worth keeping

**A notification must never cost an order.** The fan-out runs in
`transaction.on_commit`, so it cannot fire for an order that rolled back, and it
swallows and logs its own errors. By the time it runs the sale is real and the
customer is owed their produce; a failure to send a message is not a reason to
undo any of that.

**A seller hears only about their own slice.** The message names what they have
to prepare. What the whole order came to, across other farmers' produce, is not
their business, and the tests hold that line.

## Adding another kind of notification

1. Add a value to `NotificationKind`.
2. Add a `BooleanField` to `NotificationPreference` (default `True`) and a
   migration.
3. Write a `notify_*` function in `services.py`, plus a `safe_*` wrapper if it is
   called from inside a transaction that must not fail.
4. Call it from wherever the event happens, through `transaction.on_commit`.
5. Add the switch to `NotificationSettings.tsx` and the bell panel.
