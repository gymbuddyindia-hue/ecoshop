# Running & Testing EcoShop (manual review guide)

This is how you **see and test each phase yourself** before approving the next.
You don't need to be a programmer — just run two commands and open a browser.

---

## The per-phase workflow

For every phase I will:
1. Build the feature with automated tests (you'll see the passing count).
2. Give you a **runnable build** + exactly what to click to verify it.
3. **Wait for your approval** before starting the next phase.

You test manually, I keep the automated tests green. Both must pass to move on.

---

## Backend (Phases 1, 5, 6) — how to look at it

The backend has **two visual surfaces** you can click through in a browser:
the **Admin console** (manage all data) and the **Browsable API** (every endpoint,
clickable).

### 1. Start it (one time per session)

```bash
cd backend
.venv/Scripts/python manage.py runserver      # Windows
```

Leave it running. You'll see `Starting development server at http://127.0.0.1:8000/`.

### 2. Load demo data (one time, optional but recommended)

In a second terminal:

```bash
cd backend
.venv/Scripts/python manage.py seed_demo
```

This creates farmers, a customer, catalogue items, listings, and one completed
order so there's real content to look at.

### 3. Open it in your browser

| What | URL | Login |
|------|-----|-------|
| **Admin console** | http://127.0.0.1:8000/admin/ | `9000000001` / `demo1234` |
| **Browsable API** | http://127.0.0.1:8000/api/catalogue/sections/ | log in via admin first |

> Tip: log into the Admin first; that same browser session lets you click around
> the Browsable API too.

### Demo accounts (all password `demo1234`)

| Role | Mobile | What they can do |
|------|--------|------------------|
| Primary Controller | 9000000001 | Everything; delete units; change commission ratio |
| Secondary Controller | 9000000002 | Day-to-day: catalogue, approve listings, pull |
| Farmer (Ravi) | 9000000010 | Lists produce, sees own orders |
| Farmer (Suma) | 9000000011 | Has a pending listing awaiting approval |
| Customer (Asha) | 9000000020 | Places orders |

### What to try (manual test checklist)

In the **Admin console**:
- [ ] Open **Listings** — see live + a pending one. Approve the pending Tomato listing.
- [ ] Open **Catalogue → Units** — add a unit; note only data the rules allow.
- [ ] Open **Ledger entries** — see the immutable rows from the demo order. Try to
      edit one: the form is **read-only** (the ledger can never be changed).

In the **Browsable API** (after admin login):
- [ ] `GET /api/listings/inventory/` — stock summed by item (controllers only).
- [ ] `GET /api/ledger/entries/` — the financial report with totals.
- [ ] `GET /api/ledger/entries/payout/` — each farmer's 90% owed.
- [ ] `GET /api/ledger/entries/verify/` — confirms the hash chain is intact.

### Automated tests (what I run)

```bash
cd backend
.venv/Scripts/python manage.py test
```

Currently **139 tests** covering auth, permissions (including session revocation
on password reset), the listing lifecycle, listing on a farmer's behalf, checkout
splitting, and the ledger's integrity.

---

## Dashboard (Phase 2) — how to look at it

The controllers' real web UI (React). It talks to the backend, so **start the
backend first** (above), then:

### 1. Start the dashboard (PowerShell)

```powershell
cd C:\GymBuddyIndia\Apps\Eco-Shop\dashboard
npm install        # first time only
npm run dev
```

Open **http://127.0.0.1:5173** in your browser.

### 2. Sign in

Use a **controller** account (farmers/customers can't use the dashboard):

| Role | Mobile | Password |
|------|--------|----------|
| Primary Controller | 9000000001 | demo1234 |
| Secondary Controller | 9000000002 | demo1234 |

### What to try (manual test checklist)

- [ ] **Listings → Pending filter**: find the pending listing, click **Approve**,
      set a final price, **Approve & go live** — watch it flip to Live.
- [ ] On a Live listing, click **Pull**, enter a reason — it leaves the customer
      view (soft delist).
- [ ] As **Primary**, note the extra **Re-price** button on live listings
      (Secondary doesn't get override re-pricing).
- [ ] **+ List for a farmer**: pick Ravi, an item, price and stock — it appears
      Live, credited to Ravi with a "listed by" note.
- [ ] **Inventory**: live stock summed by item.

> Re-run `python manage.py seed_demo` anytime to restore a fresh pending listing.

### Android app (Phases 3–4)

Built later; runs in an emulator or on your phone via a debug build. Steps added
when that phase starts.
