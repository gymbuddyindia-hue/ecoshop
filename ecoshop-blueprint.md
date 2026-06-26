# EcoShop Build Blueprint (v1 Planning Document)

Owner: Sanin Nisar Fahad. First deployment: Makkaraparamba Panchayat, Department of Agriculture, Malappuram, Kerala. Volunteer build for district one; code ownership retained by the author for future paid deployments to other districts.

This is a planning document, not code. It is split into phases with exit criteria so work can stop and resume between sessions without losing context.

---

## 1. What we are building

Three deployables:

1. Android app (Kotlin, Jetpack Compose), role-gated. Serves Customers and Farmers.
2. Web admin dashboard (React). Serves the two Controllers.
3. Backend (API, database, file storage, immutable ledger). Recommended stack: Django plus Django REST Framework on PostgreSQL. This fits the author's Python background and gives a built-in admin surface. [Likely best fit]

Native Android is the customer-facing client only. It does not remove the need for the backend or the dashboard; it sits on top of them. [Certain]

---

## 2. Actors and roles

| Role | Surface | Core powers |
|---|---|---|
| Primary Controller (Agricultural Officer) | Web dashboard | Superuser. Overrules secondary. Edits commission ratio (double-warned). Deletes invalid units. Full reports. |
| Secondary Controller (Administrator / Secretary) | Web dashboard | Day-to-day: creates catalogue items and units, adds farmers, approves and sets final listing prices (authentication), tracks stock, lists department items, approves pull requests, assigns department deliveries. |
| Farmer (Seller) | Android app | Lists from the fixed catalogue, sets proposed price, stock, 1 to 5 photos, requests pulls, delivers own items, sees customer details for own orders. |
| Customer (Buyer) | Android app | Signs up / logs in with mobile number + password. Browses 4 sections, orders, COD or prepaid, saves addresses, views order history. No guest access. |
| Delivery personnel (department items) | None in v1 | Assigned offline by the Administrator, status marked in the dashboard. A dedicated login is a later decision. |

Section access:
- Department (via controllers): all 4 sections.
- Farmers: Fruits and Vegetables, Value Added Products, Others. Not Inputs / Micro-Nutrients.

---

## 3. Permissions matrix (key actions)

| Action | Primary | Secondary | Farmer | Customer |
|---|---|---|---|---|
| Create / edit catalogue item | Yes | Yes | No | No |
| Create unit | Yes | Yes | No | No |
| Delete unit | Yes | No | No | No |
| Add / manage farmers | Yes | Yes | No | No |
| Create listing | Yes (any section) | Yes (department items, any section) | Yes (3 sections) | No |
| Set / approve final price (go live) | Yes (override) | Yes | No (proposes only) | No |
| Pull / delist a listing | Yes | Yes | No (phones controller) | No |
| Edit commission ratio | Yes (double warning) | No | No | No |
| View immutable report | Yes | Yes (read only) | No | No |
| Edit / delete ledger entries | No | No | No | No |
| See customer details on an order | Via dashboard | Via dashboard | Own orders only | Own |

No one can edit or delete a ledger entry. The report is read and download only. [Certain this is a hard requirement from the brief]

---

## 4. Data model (core entities and key fields)

- **User**: id, role, phone, password_hash, is_active. Everyone — customers, farmers, controllers — signs up and logs in with mobile number + password. No OTP. The mobile number is the user id (chosen for rural ease of use). Forgotten passwords are reset by a controller from the dashboard. [Revised: SMS OTP dropped]
- **Section**: fixed set of 4. Not user-creatable.
- **Unit**: name (Nos, Kg, Grams, extensible), created_by, is_active. Price is always INR, not a unit.
- **CatalogueItem**: id, section, name_ml, name_en, default_unit, created_by. This is the master "Potato". Farmers select from this; they never free-type item names. This is what makes stock aggregation possible. [Certain]
- **Listing**: id, catalogue_item, seller (farmer or department), proposed_price, approved_price, unit, stock_qty, status, photos (1 to 5). One farmer's potato is one listing with its own photos and price.
  - status: draft, pending, live, out_of_stock, pulled, rejected. A pulled listing is delisted (soft), never hard-deleted, so order and ledger references survive.
- **ListingPhoto**: listing, image_ref, order_index. Compressed on upload.
- **Address**: customer, label, line, pincode, phone. Saved for reuse.
- **Order**: id, customer, created_at, payment_mode (prepaid / cod), payment_status, total.
- **Fulfilment**: order, seller, delivery_status, assigned_to. One order splits into one fulfilment per seller, because each seller delivers their own items. [Certain this split is required by farmer-delivers]
- **OrderItem**: fulfilment, listing, qty, unit_price_at_purchase, line_total.
- **CommissionRatio**: department_pct, farmer_pct, effective_from, set_by. Effective-dated and versioned so past orders keep their original split. [Certain, otherwise the report is wrong after any ratio change]
- **LedgerEntry** (append-only): see section 8.

---

## 5. Listing and pricing lifecycle (confirmed)

```
Farmer picks catalogue item, adds proposed price, stock, photos  ->  status: pending
Secondary Controller reviews, sets / approves final price        ->  status: live
Primary Controller may override price or overrule at any time
Stock reaches 0                                                  ->  status: out_of_stock (auto)
Farmer phones the controller to request removal (no in-app control)
Secondary Controller delists the item                            ->  status: pulled
```

Pull is admin-only. Farmers have no delete or pull button anywhere; they phone the controller, who delists. A pull is a soft delist (status set to pulled, hidden from sale), never a hard row deletion, so order history and ledger references survive. [Certain] An order already placed on a now-pulled listing still proceeds to delivery. Recommended: the dashboard captures a one-line reason on each pull for the action log.

Stock aggregation: each listing sells from its own stock. The dashboard shows a controller-only inventory view summing stock_qty by CatalogueItem across all listings (the "Potato total"). Customers only ever see individual listings. This is the same SUMIFS-style rollup pattern, applied to live data.

---

## 6. Order and fulfilment lifecycle

A cart can hold items from several sellers. On checkout the order splits into one fulfilment per seller.

Prepaid (Razorpay):
```
created -> payment captured by gateway -> ledger entry written
        -> fulfilment(s) live to sellers -> delivered -> completed
```

COD, UPI at delivery (any item):
```
created -> confirmed -> deliverer shows per-order UPI QR / link
        -> customer pays department account -> payment auto-confirmed
        -> ledger entry written -> delivered -> completed
```

COD, cash at delivery (any item):
```
created -> confirmed -> deliverer collects cash -> delivered
        -> cash handed to department -> deposit reconciled (marked)
        -> ledger entry written -> completed
```

All money, prepaid or COD, settles into the single department account. The 90% / 10% split to farmers is then done manually by the department from that account. Because all cash routes back to the department, COD is now safe for both farmer and department items; the earlier "farmer items prepaid only" restriction is removed.

For COD-cash the sale is only financially true once the cash reaches the department, so there are two distinct events: cash collected from the customer at the door, and cash deposited and reconciled at the department. The ledger entry is written on the money-confirmed event (UPI confirmed, or cash reconciled), not merely on delivery. Until then a COD-cash order sits in a "cash awaiting deposit" operational view, never in the financial ledger. [Reasoned recommendation, keeps the ledger equal to money the department actually holds]

Farmer-collected cash (decided): the farmer hands the full cash to the department, which then pays the farmer back their 90%. This gives the department complete visibility over every transaction at the cost of more cash movement.

---

## 7. Commission engine

- On each farmer-sold item: department gets the current department_pct (default 10%), farmer gets farmer_pct (default 90%).
- On each department item: 100% department.
- The split is computed using the CommissionRatio that was effective at the time of the order, never the current one.
- Ratio change is Primary Controller only. The dashboard shows a strict two-step confirmation before saving, stating that the change affects all future orders and cannot retroactively alter past ones.

---

## 8. Immutable ledger and reports

Design goals: accurate, append only, tamper evident, downloadable, never editable by anyone.

- **LedgerEntry** (append-only table): timestamp, order_id, fulfilment_id, listing_id, seller_id, gross_amount, department_share, farmer_share, payment_mode, payment_ref, ratio_version, prev_hash, row_hash.
- No update or delete path is exposed at the application or dashboard layer.
- Tamper-evidence: each row stores a hash of (its own data + the previous row's hash), forming a chain. Any later edit breaks the chain and is detectable. [Likely the strongest practical integrity guarantee for a government cash record without a full blockchain]
- Reports: filter by date range, section, seller, payment mode. Export to CSV and PDF. Export is read only.
- Manual payout support: because v1 uses a single department account, the report doubles as the payout sheet showing each farmer's 90% owed for the period.
- COD-cash timing: a ledger row is written only when the cash is reconciled at the department, so the ledger always equals money the department actually holds. Orders delivered but not yet deposited live in a separate collections view, not in the ledger.

---

## 9. External services to confirm in Phase 0

- Payment gateway: provisional Razorpay. UPI-first (UPI dominates Kerala), clean Android SDK, single-account settlement into the department's bank or current account. "Department UPI account" in practice means the gateway settling collections into the department's bank account with UPI as the payment rail, not a personal GPay or PhonePe handle, which would not scale or stay compliant for public collections. [Likely] Per-order dynamic UPI QR or payment links should be used for COD-UPI so each doorstep payment auto-reconciles to its order. [Likely; verify Razorpay support in Phase 0] Fees and onboarding to be verified before lock.
- Customer login: **mobile number + password** (no SMS OTP). This removes the SMS provider and the multi-week DLT registration entirely. Chosen for rural ease of use — the mobile number is the user id, the same login model everyone in Kerala already knows. Forgotten passwords are reset by a controller from the dashboard (department-assisted, no SMS/email). OTP-for-reset-only may be added later if call volume justifies it. [Revised decision]
- Object storage for photos: candidates Cloudflare R2, AWS S3, or Supabase Storage. Photos compressed before upload to protect data-light rural users.
- Hosting: managed Postgres plus a backend host (Railway or Render to start; a VPS later).

---

## 10. Phased roadmap (resumable)

Each phase lists a context brief, tasks, and an exit criterion. A fresh session can resume at any phase using this file alone.

### Phase 0: Foundations and decision lock
Brief: settle the external services and project skeleton.
Tasks: confirm v1 COD rule; verify Razorpay fees and onboarding (Test-mode keys unblock dev immediately); choose storage and hosting; set up repos (backend, dashboard, android); define environments and secrets. [SMS OTP / MSG91 / DLT removed — login is mobile + password.]
Exit: all external accounts created, repos initialized, env documented.

### Phase 1: Backend core
Brief: the spine everything else depends on.
Tasks: data model from section 4; user and role auth; catalogue, units, listings; permissions matrix enforced server-side.
Exit: an admin can create catalogue items and units; a farmer record can hold a listing; roles are enforced by tests.

### Phase 2: Admin dashboard
Brief: give the controllers their control surface.
Tasks: login; catalogue and unit management (primary-only unit delete); add and manage farmers; listing approval and final pricing; stock and aggregated inventory view; department item listing; pull / delist any listing with a short reason note.
Exit: secondary controller can take a pending listing live; primary can override.

### Phase 3: Farmer flows (Android)
Brief: the seller side of the app.
Tasks: phone plus password login; list from catalogue; upload 1 to 5 photos; set proposed price and stock; view own orders and customer details; mark own deliveries.
Exit: a farmer can list an item that appears as pending in the dashboard, and fulfil an order end to end.

### Phase 4: Customer flows (Android)
Brief: the buyer side.
Tasks: mobile-number + password register and login; browse the 4 sections; view listings and photos; cart; saved addresses with pincode limit; checkout choosing COD (department items) or prepaid.
Exit: a customer can place a valid order limited to the serviceable pincodes.

### Phase 5: Orders, payments, fulfilment
Brief: make money and goods move correctly.
Tasks: order split into per-seller fulfilments; Razorpay prepaid capture; COD confirm and cash-collected step; delivery status tracking; order history.
Exit: prepaid and department-COD orders both complete and reach the ledger.

### Phase 6: Ledger, commission, reports
Brief: the financial truth layer.
Tasks: append-only ledger with hash chain; commission engine using effective-dated ratios; primary-only ratio change with double warning; CSV and PDF export; payout sheet view.
Exit: every completed order produces one immutable, correctly-split ledger entry; reports download and reconcile.

### Phase 7: Hardening and Play Store
Brief: make it safe and shippable.
Tasks: pincode and geo limits; explicit consent design for handing customer details to farmers; input validation; load and security testing; footer copyright line ("All rights reserved, Sanin Nisar Fahad"); Play Store listing and review prep.
Exit: a clean security pass and an internal-track Play Store build.

### Phase 8: English translation layer
Brief: text-only second language.
Tasks: extract all Malayalam strings into Android string resources and backend i18n; add English translations; language toggle. No layout or logic changes.
Exit: full app usable in English with identical behaviour.

---

## 11. Decisions log (resolved)

1. Money model: all funds (prepaid, COD-UPI, COD-cash) settle to a single department account; the 90/10 split to farmers is paid manually by the department.
2. COD-cash handover: the farmer hands the full cash to the department, which pays back the 90%.
3. COD-cash ledger timing (adopted recommendation): a sale enters the immutable ledger on deposit-reconciled, not on delivery.
4. Pull / delist: admin-only, phone-initiated, soft delist, with a one-line reason captured on each pull (adopted recommendation).
5. Delivery personnel: manual assignment by the Administrator in v1, no separate login.
6. Payment gateway: Razorpay (account being set up by the owner; fees to confirm on receipt of details).
7. Customer login: mobile number + password, no SMS OTP (revised). MSG91 and DLT registration dropped. Password reset is department-assisted from the dashboard. Rationale: ease of use for rural users and removal of the multi-week DLT blocker.
8. Code ownership: volunteer build for district one; owner retains the code. A written acknowledgment for the department to sign is in the Appendix.
9. Platform: native Android (customers and farmers), React web dashboard (controllers), Django plus DRF on PostgreSQL backend.
10. Language: Malayalam first, English as a text-only translation layer in Phase 8.

---

## 12. Known risks

- Customer personal data handed to farmers for delivery. Needs a deliberate consent and a minimal-disclosure design (name, phone, address only, only for the relevant fulfilment, only while active).
- COD-cash handling needs a clear chain of custody from the door to the department plus a reconciliation step, since a delivered-but-not-deposited order is revenue the department has not yet received. The honesty of the deposit mark is the main control point. Per-order UPI QR for COD-UPI removes this risk on that path.
- Single-device or low-connectivity rural use may need offline tolerance later, in line with earlier field-tool thinking.

---

## Appendix A: Code ownership acknowledgment (for the department to sign)

The text below is a plain acknowledgment, not a legal contract, intended to record the ownership understanding in writing. The author should have it reviewed by a competent authority before relying on it. [Not legal advice]

> This is to acknowledge that the EcoShop application, including its source code, design, and underlying system, has been developed on a voluntary basis for the Makkaraparamba Panchayat Department of Agriculture by Mr. Sanin Nisar Fahad. The Department acknowledges that Mr. Sanin Nisar Fahad retains full ownership of and all rights to the software and its source code. The Department is granted the right to use the application for its own operations. Any future deployment of the application for other departments or districts, and any commercial arrangement arising from it, shall be at the sole discretion of Mr. Sanin Nisar Fahad as the owner of the code.
>
> For and on behalf of the Department of Agriculture, Makkaraparamba Panchayat:
>
> Name: ______________________   Designation: ______________________
>
> Signature: ______________________   Date: ______________________

Note on the app footer: software is protected by copyright, not patent, so the footer line should read "All rights reserved. Sanin Nisar Fahad." A patent claim would be the wrong legal instrument here. [Certain on the concept; not legal advice]
