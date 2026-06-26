# EcoShop Backend

Django 6 + DRF + PostgreSQL API. The spine for the admin dashboard and the
Android app. See `../ecoshop-blueprint.md` for the full plan; this implements
**Phase 1 (Backend core)**.

## Stack

- Django 6, Django REST Framework, SimpleJWT (phone + password auth)
- SQLite locally, PostgreSQL in production (`DATABASE_URL`)
- Pillow for listing photos, django-cors-headers for the dashboard

## Apps (`apps/`)

| App | Entities |
|-----|----------|
| `accounts` | `User` (phone-based, role-gated: primary/secondary/farmer/customer) |
| `catalogue` | `Section` (4, seeded), `Unit`, `CatalogueItem` |
| `listings` | `Listing`, `ListingPhoto` |
| `orders` | `Address`, `Order`, `Fulfilment`, `OrderItem` |
| `ledger` | `CommissionRatio`, `LedgerEntry` (append-only hash chain) |

## Setup

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Windows
cp .env.example .env            # then edit secrets
python manage.py migrate
python manage.py createsuperuser --phone 9999999999 --role primary
python manage.py runserver
```

## Endpoints (Phase 1)

Auth (mobile number + password, no OTP):
- `POST /api/auth/signup/` — customer self-registration `{phone, name?, password}`
- `POST /api/auth/token/` — login `{phone, password}` → access + refresh JWT
- `POST /api/auth/token/refresh/`
- `GET  /api/auth/me/` — current user profile

Catalogue (role-gated per §3):
- `GET  /api/catalogue/sections/` — read-only, all authenticated users
- `…/units/` — controllers create/edit; **Primary only** may delete
- `…/items/` — controllers create/edit; everyone reads (`?section=<slug>` filter)

Listings (§5 lifecycle):
- `…/listings/` — farmer create (pending) / role-filtered list
- `…/listings/{id}/approve|reject|pull/` — controller lifecycle actions
- `…/listings/{id}/photos/` — upload (1–5), owner or controller
- `…/listings/inventory/` — controller stock rollup by item

Orders (§6):
- `…/orders/addresses/` — customer manages own
- `POST …/orders/` — checkout (cart → per-seller split); `GET` own/all
- `…/orders/{id}/collect_cash|confirm_payment/` — controller money events
- `…/orders/fulfilments/` — farmer delivery slices / controller all

Ledger & reports (§7, §8):
- `…/ledger/commission-ratios/` — controllers read; **Primary** adds (sum=100)
- `…/ledger/commission-ratios/current/` — effective ratio now
- `…/ledger/entries/` — filterable report (`date_from/date_to/section/seller/payment_mode`) with totals
- `…/ledger/entries/export|payout|verify/` — CSV, payout sheet, hash-chain check

- `GET  /admin/` — controllers' interim control surface

## Tests

```bash
python manage.py test
```

Ledger tests cover the hard requirements from §8: append-only, hash-chained,
non-editable, and exact commission reconciliation.

## Notes

- The `LedgerEntry` model blocks `update`/`delete` in code — no row is ever
  editable, in addition to no API exposing it.
- `Section` is seeded by migration and is not user-creatable.
- A blank `DATABASE_URL` falls back to SQLite; set a `postgres://` URL for prod.
