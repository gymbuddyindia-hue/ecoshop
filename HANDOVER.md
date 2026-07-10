# Eco-Shop — Handover & Operations Guide

**For:** Makkaraparamba Agricultural Office, Department of Agriculture
**Prepared by:** GymBuddy India
**App:** Eco-Shop — a role-gated agricultural marketplace (farmers list produce, customers buy, the office controls everything and handles the money).

---

## 0. How it works (please read first)

Eco-Shop has **three parts that all talk to one central server**:

1. **The Android app** — used by *customers* (to shop) and *farmers* (to list produce and deliver). One app; it shows the right screens based on who logs in.
2. **The web dashboard** — used by *you* (the controllers/office) from any computer browser.
3. **The backend server** — the "brain". It holds the single shared database and does all the real work.

> **Your data is always on the server, never only on a phone.** The app stores nothing important on the device (only the login token). Every product, order, price, photo, and rupee is recorded on the server. So: a lost or wiped phone loses no data; two staff see the same live information; and if you reinstall the app and log in, everything is still there. Back up the *server database* (Section 5) and you have backed up everything.

**Payment principle:** *All money goes to the department first.* Whether a customer pays cash, UPI at delivery, or (later) online, it is collected by the office. The office then pays each farmer their share (default 90%). The dashboard's Reports page tracks every rupee and produces the farmer payout sheet.

**Platform note:** the app is **Android only** today. iPhone users cannot install it. If you later need to reach iPhone customers, a mobile-website version of the *shop* can be added using the same server (ask the developer); the farmer/office side can stay Android.

---

## 1. Who does what

| Task | Who | Technical? |
|---|---|---|
| One-time deploy of the server + dashboard | A person comfortable with websites/GitHub (an IT contact or the developer) | Yes — about 1 hour, Section 2 |
| Publishing the app to the Play Store | Same technical person | Yes — Section 4 |
| Turning on online payments (Razorpay) | **A developer** (not just a settings change — see Section 3) | Yes — later |
| Day-to-day running (approve listings, manage farmers, payouts) | Office staff (controllers) | No — Section 6 |

You need a technical helper **only for the initial setup and for Razorpay**. Everyday operation is done from the dashboard with no technical skill.

---

## 2. One-time setup (technical helper, ~1 hour)

### Accounts to create first (all have free tiers)
- **GitHub** — to hold the code (you already have the repo: `SNF1/ecoshop`).
- **Render** (render.com) — runs the server + dashboard, and gives you a free web address.
- **Cloudflare R2** *or* **AWS S3** — stores the produce photos. (Cloudflare R2 has a generous free tier.)
- A **domain name** is **optional** — Render gives you a free `https://something.onrender.com` address that works for launch. Buy a custom `.in` domain later only if you want a prettier address.

### A. Deploy the server + dashboard (Render)
1. Sign in to **render.com** with the GitHub account.
2. **New + → Blueprint** → choose the `SNF1/ecoshop` repository.
3. Render reads the included `render.yaml` and automatically sets up the web service **and** a free Postgres database. It generates the security key and turns off debug mode for you.
4. Click **Apply / Create**. Wait for the first build to finish (a few minutes). It builds the dashboard, prepares files, and sets up the database automatically.
5. You now have a live address like `https://ecoshop.onrender.com`. Opening it shows the dashboard login. **The dashboard "just works" at this address — it does not need a separate website or domain.**

> Free tier caveat: the free server "sleeps" after ~15 minutes of no use, so the first request after idle takes ~30 seconds to wake. Fine for a pilot. When you want it always instant, upgrade the Render service to the cheapest paid tier.

### B. Photo storage (so photos survive updates)
The server's own disk is wiped on every update, so photos must live in object storage.
1. Create a bucket in **Cloudflare R2** (or AWS S3).
2. Get four values: bucket name, access key, secret key, and endpoint URL.
3. In Render → your service → **Environment**, fill in:
   - `STORAGE_BUCKET`, `STORAGE_ACCESS_KEY`, `STORAGE_SECRET_KEY`, `STORAGE_ENDPOINT`
4. Save. Render redeploys automatically. (If you launch without seller photos, you can skip this and add it later.)

### C. Create the first office (controller) login
1. In Render → your service → **Shell** tab.
2. Run (use the office's real mobile number and a strong password):
   ```
   cd backend
   python manage.py create_controller --phone 9000000001 --name "Primary Officer"
   ```
   It asks for a password (hidden). For a second controller, add `--secondary`.
3. Go to `https://<your-address>/` and sign in with that mobile number + password.

### D. First-run configuration (in the dashboard)
Once logged in:
- **Delivery areas** → add the real pincodes the office delivers to (the two seeded examples, `676301` / `676509`, are placeholders — confirm and replace).
- **Reports → Department UPI** → enter the office's UPI ID and payee name. This is the QR customers scan when they pay "UPI at delivery." (Until this is set, the app tells deliverers the UPI is not configured.)
- **Farmers** → add farmer accounts (mobile + password). Farmers cannot self-register; you create them. Customers self-register from the app.
- **Catalogue** → check the sections/items/units are what you want; add any missing items.

You are now live for **Cash on Delivery and UPI-at-delivery** orders.

---

## 3. Online payments (Razorpay) — planned, later

**Honest status:** online prepaid payment is **not finished** in the app yet. It is deliberately switched **off**, and the "Pay now" option is hidden. Turning it on is **not just a setting** — a developer must connect the Razorpay payment flow first. Cash and UPI-at-delivery work fully without any of this.

### Step 1 — Get the Razorpay account (office can start now; takes 2–3 weeks)
1. Sign up at **razorpay.com** as the department/office (business account).
2. Complete **KYC** (business documents, bank account). This is the part that takes time — start early.
3. Once approved, from the Razorpay Dashboard get the **Key ID** and **Key Secret** (use Test-mode keys first to trial, then Live keys).

### Step 2 — A developer completes the integration
The groundwork is in place (the money-recording and commission-split logic already exist and are tested). A developer still needs to:
- Add the Razorpay SDK and create a Razorpay payment order at checkout.
- Add a webhook that verifies Razorpay's payment confirmation and calls the existing "payment confirmed" logic (which writes the ledger entry and settles the order).
- Add the payment screen in the app.
This is a focused, well-scoped piece of work because the accounting side is done.

### Step 3 — Switch it on
After the developer finishes, in Render → Environment set:
- `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` (from Step 1)
- `PREPAID_ENABLED=True`

and rebuild the app with the "Pay now" option shown. Cash/UPI are unaffected throughout.

---

## 4. Publishing the Android app to the Play Store

### A. One-time: a signing key (identity of your app)
On the technical helper's computer, inside the `android` folder, create the app's signing key once and keep it safe forever (losing it means you can never update the app again):
```
keytool -genkeypair -v -keystore ecoshop-release.jks -alias ecoshop -keyalg RSA -keysize 2048 -validity 10000
```
Then copy `android/keystore.properties.example` to `android/keystore.properties` and fill in the passwords/alias you just chose. **Never share or commit these two files** (`.jks` and `keystore.properties`).

### B. Build the release app
From the `android` folder, using your live server address:
```
gradlew bundleRelease -PapiBaseUrl=https://<your-address>/
```
This produces an **`.aab`** file (the format the Play Store wants) at
`android/app/build/outputs/bundle/release/app-release.aab`.
(Use `assembleRelease` instead if you specifically need an `.apk` for direct sideloading.)

> Before each new release, increase `versionCode` (and update `versionName`) in `android/app/build.gradle.kts`. It currently starts at versionCode 1 / versionName 0.1.

### C. Upload to the Play Store
1. Create a **Google Play Console** account (one-time US$25).
2. **Create app** → fill in the store listing (name "Eco-Shop", description, screenshots, icon, privacy policy URL — you must provide a privacy policy since the app collects names, phone numbers, and delivery addresses).
3. Upload the `.aab`, complete the content/data-safety questionnaires, and submit for review. First review typically takes a few days.
4. Start with **Internal testing** (share with a few office phones) before **Production**.

---

## 5. Maintenance, backups, security

- **Database backups:** Render's managed Postgres has automatic backups; confirm they're enabled and note how to restore. This database *is* all your data — protect it.
- **Photo backups:** your R2/S3 bucket holds the photos; keep its credentials safe.
- **Updating the app/website:** push changes to GitHub → Render rebuilds the website automatically; the phone app must be rebuilt (Section 4) and re-uploaded for app changes.
- **Security already built in:** passwords are securely hashed; login is rate-limited and locks an account after repeated wrong attempts; the connection is HTTPS only; photos added to live listings need office approval before customers see them; the money ledger is tamper-evident.
- **Keep private:** the `.jks` signing key, `keystore.properties`, all `STORAGE_*` and `RAZORPAY_*` keys, and the Render database credentials. Anyone with these can impersonate or damage the service.
- **Forgot password:** there is no email/SMS reset (by design). A controller resets any farmer's or customer's password from the dashboard (Farmers / Customers pages).

---

## 6. Everyday operations (office staff — no technical skill needed)

All from the dashboard at your web address:
- **Listings / Photo checks:** approve farmer produce and set the final price; approve photos farmers add to live listings; pull a listing from sale with a reason.
- **Farmers / Customers:** add or deactivate farmer accounts; help anyone who forgot a password by resetting it.
- **Delivery areas:** manage which pincodes you deliver to.
- **Inventory:** see total live stock per item across farmers.
- **Reports:** the money ledger (every sale, department vs farmer share), the **payout sheet** telling you what to pay each farmer, and CSV export. Confirm cash/UPI collection with **Confirm payment** so it enters the ledger.

Farmers use the app to list produce, add photos, see orders assigned to them, show the department UPI QR at UPI deliveries, and mark deliveries done. Customers use the app to browse, add addresses, and order (Cash on Delivery or UPI at delivery for now).

---

## 7. Limitations & who to call

- **Android only** (no iPhone app yet).
- **Online card/UPI prepayment** needs the developer step in Section 3; cash and UPI-at-delivery work now.
- Initial deploy and Razorpay integration need a technical person; everything else is done from the dashboard.

For code-level help, the repository is `github.com/SNF1/ecoshop`; a developer can read this file, `backend/.env.example` (every configuration setting explained), and `render.yaml` (the deploy recipe) for the technical details.

---

*Prepared by GymBuddy India. © 2026 GymBuddy India. All rights reserved.*
