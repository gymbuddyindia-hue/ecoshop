# EcoShop — Phase 0 Setup Checklist

This document is for the **owner and the department** to action the external
accounts EcoShop depends on. None of it is code. See `../ecoshop-blueprint.md` §9.

## What changed: no SMS OTP

Customer login is now **mobile number + password**, the same as farmers and
controllers — chosen so ordinary Makkaraparamba users find signup effortless and
familiar (the mobile number is the user id).

**This removes two whole tasks from Phase 0:**
- ❌ **MSG91 / SMS provider** — no longer needed.
- ❌ **DLT registration** — no longer needed (it existed only for OTP). This was
  the multi-week blocker; the project is no longer waiting on telecom approval.

Forgotten passwords are handled by **department-assisted reset**: a customer
calls/visits the office and the Administrator resets the password from the
dashboard in two clicks. No SMS, no email. (OTP-for-reset-only can be added later
if call volume ever justifies it.)

---

## The only remaining external account: Razorpay (payments)

Money from prepaid, COD-UPI, and COD-cash all settles into the **single
department bank account** (blueprint §6). The account must be in the entity's
name — never a personal UPI handle.

- [ ] Sign up at `razorpay.com` with the **department's official email**.
- [ ] Choose business type (**Government / Society / Other** — per admin office advice).
- [ ] Complete KYC: entity **PAN**, **bank account proof** (cancelled cheque /
      statement of the department account), **authorized signatory ID**,
      registration proof.
- [ ] Enable **UPI** (primary), plus cards/netbanking as needed.
- [ ] Confirm **Payment Links** and **dynamic QR (Smart Collect)** are available
      — required for COD-UPI doorstep auto-reconciliation (§6).
- [ ] Get the **fee/MDR rate card in writing** during activation.
- [ ] **Generate Test Mode keys now** → hand to owner so the payment + ledger
      flow can be built and tested before Live activation.
- [ ] After KYC approval, generate **Live keys** and set a `payment.captured` webhook.

**Test Mode works immediately with no KYC** — this is the one item that unblocks
backend payment development today.

---

## Other Phase 0 items (unchanged)

- [ ] **Object storage** for listing photos — pick one of Cloudflare R2 / AWS S3 /
      Supabase Storage. Photos are compressed before upload (data-light rural users).
- [ ] **Hosting** — managed Postgres + a backend host (Railway or Render to start).
- [ ] **Repos / env** — done: monorepo initialized, `backend/.env.example` documents secrets.

---

## Where these values land in code

Keys are stubbed in `backend/.env.example`. After the Razorpay account exists,
copy them into `backend/.env`:

```
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
```

> Operational guidance only — provider document lists, entity-type options, and
> fees change over time. Confirm specifics on the live Razorpay dashboard or with
> support, and route PAN/bank decisions through the department's administrative office.
