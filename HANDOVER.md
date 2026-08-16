# Eco-Shop: Handover and Go-Live Guide

**For:** Makkaraparamba Agricultural Office, Department of Agriculture
**Prepared by:** GymBuddy India
**About:** Eco-Shop is a mobile marketplace where local farmers list produce, customers buy it, and the office controls listings, deliveries and money.

This guide covers **setting up and maintaining** the server: deployment,
environment variables, backups and security.

> **Looking for how to use Eco-Shop?** Read
> **[ECOSHOP-GUIDE.md](ECOSHOP-GUIDE.md)** instead. That is the complete guide
> to what the office, farmers and customers each do, how orders and money flow,
> and how delivery charges work. It is the one to give to office staff. This
> document is for whoever looks after the server.

---

## Current status (what is already done)

GymBuddy India has already completed the technical setup. As of this guide:

- **The server and dashboard are live** at **`https://www.ecoshopkerala.com`**.
- **Photo storage is on** (photos are saved in the database and survive updates).
- **The privacy policy is live** at **`https://www.ecoshopkerala.com/privacy/`**.
- **Eco-Shop is delivered as an installable website (a PWA)**, straight from the web address (Section 8). It works on **both iPhone and Android** with no app store, and that is the launch route. The Play Store is not being used.
- **A native Android app is also built and signed**, kept for the future. You have two files:
  - **`Eco-Shop-v0.4.aab`** the file that would be uploaded to the Google Play Store.
  - **`Eco-Shop-v0.4.apk`** an installable copy for testing on an Android phone.

So the only steps left for go-live are: **finish the dashboard setup (Section 7)** and **share the web address so people install it (Section 8)**. Sections 4 to 6 are kept as a record of how the server was set up, in case it ever needs to be rebuilt.

---

## 1. How Eco-Shop works (please read first)

Eco-Shop has three parts that all connect to one central server:

1. **The Android app** used by customers (to shop) and farmers (to list produce and deliver). It is one app that shows the right screens based on who logs in.
2. **The web dashboard** used by the office from any computer browser.
3. **The server** the "brain" that holds the single shared database and does all the work.

**Your data is always on the server, never only on a phone.** The app keeps nothing important on the device (only the login token). Every product, order, price, photo and rupee is recorded on the server. So a lost or wiped phone loses no data, two staff see the same live information, and reinstalling the app and logging in brings everything back. Backing up the server database (Section 9) backs up everything.

**Money principle:** all customer money goes to the department first (cash, the department's UPI at delivery, or online later). The office then pays each farmer their share (default 90%). The dashboard's Reports page tracks every rupee and produces the farmer payout sheet.

**Platform:** everyone can use Eco-Shop today by installing it from the web address on **both iPhone and Android** (Section 8). A dedicated Android app is also built and ready to publish to the Google Play Store; a dedicated iPhone (App Store) app is not built, but iPhone users get the full experience through the browser version.

---

## 2. Who does what

| Task | Who | Technical? |
|---|---|---|
| One-time setup of the server and dashboard | A technical helper (developer or IT contact) | Yes, about 1 hour, Sections 4 to 7 |
| Building the phone app file | GymBuddy India or a technical helper | Yes, Section 8 |
| Uploading the app to the Play Store | The department (from your Play Console account) | Some, Section 8 |
| Turning on online payments (Razorpay) | A developer | Yes, later, Section 10 |
| Day-to-day running (approve listings, farmers, payouts) | Office staff | No, Section 11 |

You need a technical helper only for the initial setup, the app build, and Razorpay. Everyday operation is done from the dashboard with no technical skill.

> If GymBuddy India has already deployed the server for you, you can skip Sections 4 to 7, use the web address you were given, and start at Section 8 (the app) after checking the setup in Section 7.

---

## 3. Accounts you will need (all have free options)

- **GitHub** holds the code (the repository is `SNF1/ecoshop`).
- **Render** (render.com) runs the server and dashboard, and gives a free web address.
- **Neon** (neon.tech) holds the database (all your data). Free, and it does not expire.
- **Google Play Console** (one-time fee of about US$25) to publish the Android app.
- A **domain name**. `ecoshopkerala.com` is registered and in use. Render also keeps a free address (`https://ecoshop-jxk1.onrender.com`), which still works and is a useful fallback if the domain ever lapses.
- **Cloudflare R2** (optional but recommended) for produce photos. Free, and it keeps the database small. See Section 6.

No payment card is required for this setup.

> **Why the database is on Neon and not on Render.** Render's free database is deleted 30 days after it is created, whichever way you use it. That happened once during setup and took the site down. Neon's free database has no such expiry. **Never move the database back to a free Render Postgres.**

---

## 4. Deploy the server and dashboard (Render)

### First, create the database (Neon)

1. Sign up at **neon.tech** (free, no card) and create a project named `ecoshop`.
2. On the project dashboard, copy the **connection string**. Choose the **direct** connection string, not the pooled one (Django keeps long-lived connections and the pooled endpoint needs extra configuration). It looks like `postgresql://user:password@ep-something.aws.neon.tech/dbname?sslmode=require`.
3. Keep that string safe; you paste it into Render in the next part. Anyone holding it can read all your data.

### Then, deploy the server and dashboard (Render)

1. Sign in to **render.com** using the GitHub account (this lets Render read the code).
2. Click **New +** then **Blueprint**.
3. Choose the `SNF1/ecoshop` repository. If it is not listed, click to configure GitHub access and grant Render access to that repository.
4. Render reads the included setup file and prepares the **web service**. It generates the security key and turns off debug mode for you. It does **not** create a database, on purpose (see Section 3).
5. When asked for the values marked "sync: false", paste your Neon connection string into **`DATABASE_URL`**. (You can also add it afterwards on the service's **Environment** tab; the service will not work until it is set.)
6. Click **Apply** (or **Create Services**) and wait for the first build to finish (a few minutes) until the service shows **Live**. The first build creates all the database tables in Neon automatically.
7. At the top of the service page you will see your web address, for example `https://ecoshop-jxk1.onrender.com`. Opening it shows the dashboard login page. The dashboard works at this address with no separate website needed.

> Free tier note: the free server sleeps after about 15 minutes of no use, so the first request after idle takes around 30 to 50 seconds to wake. This is fine for a pilot. Upgrade the Render service to the cheapest paid tier when you want it always instant.

---

## 5. Create the first office login

No account exists yet, so create the first controller using environment variables:

1. On the `ecoshop` service, open the **Environment** tab.
2. Add these three variables (click Add Environment Variable for each):

| Key | Value |
|---|---|
| `BOOTSTRAP_CONTROLLER_PHONE` | the office's real mobile number, for example 9000000001 |
| `BOOTSTRAP_CONTROLLER_PASSWORD` | a strong password you choose (at least 6 characters) |
| `BOOTSTRAP_CONTROLLER_NAME` | Primary Officer |

3. Click **Save Changes**. Render redeploys automatically. Wait until it shows **Live** again. During that deploy the account is created.
4. Open your web address and sign in with that mobile number and password.
5. For security, go back to **Environment** and delete `BOOTSTRAP_CONTROLLER_PASSWORD` after you have logged in successfully. (It will not reset an existing account, but there is no reason to keep the password there.)

This first account is the **Primary Controller** (the office's main login).

### Adding the other controller logins (Primary and Secondary)
Once the Primary Controller is signed in, all other office logins are created from the dashboard, with no technical steps:

1. In the dashboard sidebar, open **Controllers** (visible to the Primary Controller only).
2. Click **+ Add controller**, enter the person's name, mobile number, a password you choose, and the role (**Secondary Controller** for a normal officer, or **Primary Controller** for another main officer).
3. Give that person their mobile number and password. They sign in at the same web address.
4. To change any controller's password (including your own), use **Reset password** on that row. To stop an account, use **Deactivate**.

So: the **Primary Controller** login is the one you set in the environment variables above; the **Secondary Controller** login (and any others) are added from the **Controllers** page. There is no limit; the office manages its own staff logins.

### If you are ever locked out of the main office login

If there is another working Primary Controller, the simplest fix is to have them reset your password from the **Controllers** page. If **no** office login works at all (for example the only password was forgotten), recover it from Render with no technical tools:

1. On the `ecoshop` service, open the **Environment** tab.
2. Make sure `BOOTSTRAP_CONTROLLER_PHONE` is the office number and `BOOTSTRAP_CONTROLLER_PASSWORD` is the new password you want, then add one more variable: `BOOTSTRAP_CONTROLLER_RESET` = `1`.
3. Click **Save Changes** and wait for the redeploy to show **Live**. During that deploy the office login's password is reset to the value above.
4. Sign in with the office number and that new password.
5. **Important:** go back and **delete** `BOOTSTRAP_CONTROLLER_RESET` (leaving it on would reset the password again on every future update).

---

## 6. Turn on photo storage

So that produce photos survive server updates, store them in the database (no extra account or card needed):

1. On the `ecoshop` service, open the **Environment** tab.
2. Add one variable:

| Key | Value |
|---|---|
| `USE_DB_FILE_STORAGE` | `True` |

3. Click **Save Changes** and wait for the redeploy to be **Live**.

From now on every produce photo a farmer uploads is stored in your database and survives all future updates. This is the simplest option and is fine to launch with.

> **Watch the space.** Free database plans are small (in the region of half a gigabyte). Because photos are stored inside the database, a few hundred farmer photos can fill it, and then new uploads start failing. Check your usage on the Neon dashboard now and then.
>
> **The lasting fix (free, recommended once you are past the first weeks):** move photos to Cloudflare R2, which has far more free space and keeps the database small and quick to back up. Create a free R2 bucket at cloudflare.com, then on the Render **Environment** tab set `STORAGE_BUCKET`, `STORAGE_ACCESS_KEY`, `STORAGE_SECRET_KEY` and `STORAGE_ENDPOINT`, and remove `USE_DB_FILE_STORAGE`. The code already supports this; no new development is needed. Photos uploaded before the switch stay in the database and keep working.

---

## 7. First-time setup inside the dashboard

Sign in at your web address, then:

1. **Controllers:** add your Secondary Controller(s) so other office staff can sign in (see Section 5).
2. **Delivery areas:** add the real pincodes you deliver to, and remove the sample ones.
3. **Reports, Department UPI:** enter the office UPI ID and payee name. This is the QR customers scan when they pay UPI at delivery.
4. **Farmers:** add your farmer accounts (mobile number plus password). Farmers cannot register themselves. Customers register themselves from the app.
5. **Catalogue:** check the sections, items and units, and add anything missing.

At this point you are live for **Cash on Delivery** and **UPI at delivery** orders.

**Optional, and only when you want distance-based delivery charges on farmers'
produce.** Until all three of these are done, every order is charged exactly as
it is today, so there is no rush and nothing breaks if you stop halfway.

6. **Delivery areas:** open each pincode and record its **location** (latitude and longitude). In Google Maps, right click the place and click the numbers at the top of the menu to copy them.
7. **Farmers:** set each farmer's **pickup pincode**, which must be one of the pincodes above. Farmers added before this existed will have it blank.
8. **Distance charges:** add the bands, for example 0 to 5 km, 5 to 15 km, and 15 km and above, each with its own minimum order and charge. Leave the last band's "up to" empty so it covers every longer distance. The page warns you if the bands leave a gap or overlap; take those warnings seriously, because a gap means an order that falls into it is charged nothing at all.

Your privacy policy is also live at your web address followed by `/privacy/`, that is `https://www.ecoshopkerala.com/privacy/`. You will need this link when publishing the app.

---

## 8. Getting Eco-Shop to people

There are two ways people use Eco-Shop, and **both share the same server and the same accounts**. Someone who signs up in the browser version today can later install the Play Store app and log in with the same mobile number and password to find everything exactly as they left it. Nothing is lost in the switch.

### Right now: install from the browser (iPhone and Android, no Play Store needed)
Your live web address is already a full app that people can install to their phone's home screen. This works **today**, on **both iPhone and Android**, while the Play Store review is pending.

Share your web address (`https://www.ecoshopkerala.com`) with customers and farmers, and tell them:

- **On Android:** open the address in **Chrome**, then tap **Install** (the button on the screen, or Chrome's menu → "Install app").
- **On iPhone:** open the address in **Safari**, tap the **Share** button, then **Add to Home Screen**.

An Eco-Shop icon appears on their phone and opens full-screen like a normal app. Customers sign up and shop; farmers sign in with the login the office gave them. (The first action after a quiet spell may take up to a minute while the free server wakes.)

This is the recommended way to launch immediately. The Play Store app below is the same thing, listed in the store, for later.

### The Play Store app

**The app is already built and signed by GymBuddy India.** You have two files:

- **`Eco-Shop-v0.4.aab`** the file you upload to the Google Play Store.
- **`Eco-Shop-v0.4.apk`** an installable copy to test on an Android phone before publishing.

Both are already set to talk to your live server. You do **not** need any developer tools to publish; only a Google Play Console account.

### A. Test it on a phone first (recommended)
1. Copy `Eco-Shop-v0.4.apk` to an Android phone.
2. Tap it and allow "install from unknown sources" if asked.
3. Open the app and create a customer account (sign up with a mobile number). That confirms the app is talking to your live server. The first action after a quiet spell may take up to a minute while the free server wakes; this is normal.
4. To see products, add a department item (or a farmer's listing) from the dashboard, then browse in the app.

### B. Publish to the Play Store
1. Create a **Google Play Console** account (one-time fee about US$25) at play.google.com/console.
2. Click **Create app** and fill in the listing: app name (Eco-Shop), short and full description, app icon, screenshots, and category.
3. Provide the **privacy policy URL**: `https://www.ecoshopkerala.com/privacy/`.
4. Complete the **Data safety** and **Content rating** questionnaires (the app collects names, mobile numbers and delivery addresses, which you declare here).
5. Upload **`Eco-Shop-v0.4.aab`**. Accept **Play App Signing** when offered (Google securely manages the final signing key).
6. Start with **Internal testing** to try it on a few office phones, then move to **Production** and submit for review. The first review usually takes a few days.

> If filling in the Play Console listing is uncomfortable without technical help, GymBuddy India can do the upload for you, either from your account (add gymbuddyindia@gmail.com as a user in Play Console) or by publishing on your behalf.

### C. Technical record (for a future developer, not needed for normal use)
The app is signed with a release key held by GymBuddy India. The key file lives at `android/ecoshop-release.jks` and its password is stored securely by GymBuddy India (kept out of this document on purpose, and never committed to the code). Keep both backed up: losing the key means future updates must use a new one.

To build a new version (for example after a change, or to point at a custom domain), from the `android` folder on a computer with Java (JDK 17) and the Android SDK:
```
gradlew bundleRelease -PapiBaseUrl=https://www.ecoshopkerala.com/
```
This produces `android/app/build/outputs/bundle/release/app-release.aab`. Before each new release, increase `versionCode` (and update `versionName`) in `android/app/build.gradle.kts` (currently versionCode 4, versionName 0.4).

> **Target API level.** Google Play rejects new uploads that target an old version of Android, and the required level rises every year (API 36 from 31 August 2026). `targetSdk` and `compileSdk` in `android/app/build.gradle.kts` must be raised to match, which usually also means raising the Android Gradle Plugin and Gradle versions. This is the one piece of routine maintenance the app cannot skip.

---

## 9. Maintenance, backups and security

- **Database backups (important, please read).** The database on Neon holds **everything**: logins, farmers, the catalogue, every order, the money ledger, and the produce photos. Free database plans do **not** include the kind of automatic backups you can rely on, so treat backups as your job, not the provider's.
  - Neon keeps a short **history** that lets you restore the database to an earlier point in time (typically only the last day or so on the free plan). That protects you from a mistake noticed quickly. It does not protect you from losing the account.
  - **Take your own copy at least monthly**, and always before any big change. To do it: open the project's `scripts` folder and **double-click `Backup Database.cmd`**. A black window opens and asks for the connection string. Paste in the same value as `DATABASE_URL` in Render (nothing appears on screen as you paste, which is normal) and press Enter. When it says **Backup complete**, the file `ecoshop-backup-YYYY-MM-DD.sql` is sitting in that same folder. Press any key to close.
  - Advanced: from a PowerShell window you can run `.\backup-database.ps1 -OutputFolder "D:\OneDrive\EcoShopBackups"` to save straight into a cloud-synced folder.
  - If it says the backup **FAILED**, do not treat the file as a backup. Fix the problem and run it again.
  - **Keep at least one copy off this computer** (cloud drive or external disk). A backup sitting only on the machine that dies is not a backup.
  - **The backup tool:** the script needs `pg_dump`, which is included with pgAdmin 4. It is already installed on the office computer used for setup. On a new computer, install it with `winget install --id PostgreSQL.pgAdmin`, then run `.\backup-database.ps1 -Check` to confirm the tool is found.
  - **To restore**, use `scripts/restore-database.ps1`. It refuses to write over a database whose name does not look like a scratch copy, so it cannot be pointed at the live one by accident.
    ```
    cd scripts
    pwsh -File restore-database.ps1 -BackupFile ecoshop-backup-YYYY-MM-DD.sql
    ```
    After a real disaster, point `DATABASE_URL` in Render at the restored database and redeploy. To overwrite the live database in place instead, add `-Live` and type the database name when asked.
  - **The operator's backup guide** (how often, where copies live, and recovering on the day) is [docs/backup-guide.md](docs/backup-guide.md), also supplied as **Eco-Shop Backup Guide.docx**.
  - **Rehearse the restore, once, before you need it.** A backup nobody has restored is a rumour rather than a plan. The full A to Z is in [docs/restore-rehearsal.md](docs/restore-rehearsal.md): where to find the connection strings, how to make the scratch database on Neon, and what to check afterwards. Write down how long it took, because on the bad day that is how long you are down for.
- **Expired login tokens** are cleared automatically every time the software is deployed. The free hosting plan has no scheduler, so if several months pass with no update, click **Manual Deploy** on Render once to run the clean-up. It only removes expired logins, never orders, money or photos.
- **Updating the software:** changes pushed to GitHub cause Render to rebuild the website automatically. The phone app must be rebuilt (Section 8) and re-uploaded for app changes.
- **Built-in security:** passwords are stored securely (never in plain text); login is rate-limited and locks an account after repeated wrong attempts; connections are HTTPS only; photos added to live listings need office approval before customers see them; the money ledger is tamper-evident. The dashboard also runs with strict browser protections (a content-security policy) so that even a malicious link cannot hijack a signed-in session.
- **Using more than one device:** the same login works on several devices at once (for example an officer's phone and the office computer). This is normal and safe. **Resetting a password immediately signs that person out on every device**, so if an account is ever misused, resetting the password (below) is the fastest way to lock the old holder out. Deactivating an account also blocks it at once.
- **Keep private:** the signing key (`.jks`) and `keystore.properties`, all values in the Render Environment tab, and the database credentials. Anyone with these can impersonate or damage the service.
- **Forgot password:** there is no email or SMS reset (by design). A controller resets any farmer's or customer's password from the dashboard. If you are ever locked out of the *main office login itself*, see the recovery note at the end of Section 5.

---

## 10. Online payments (Razorpay), planned for later

**Honest status:** online prepaid payment is **not finished** yet. It is deliberately switched off and hidden in the app. Cash and UPI at delivery work fully without it. Turning it on is not just a setting; a developer must connect the Razorpay payment flow first.

**Step 1, get the account (start early, takes 2 to 3 weeks):** sign up at razorpay.com as the office (business account) and complete KYC (business documents and bank account). Once approved, obtain the Key ID and Key Secret.

**Step 2, a developer completes the integration:** the money-recording and commission-split logic already exist and are tested. A developer needs to add the Razorpay payment step at checkout, add a confirmation webhook that calls the existing "payment confirmed" logic, and add the payment screen in the app.

**Step 3, switch it on:** after the developer finishes, set `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` and `PREPAID_ENABLED=True` in the Render Environment tab, and release an updated app. Cash and UPI are unaffected throughout.

---

## 11. Everyday operations (office staff, no technical skill)

All from the dashboard at your web address:

- **Listings and Photo checks:** approve farmer produce and set the final price; **list produce for a farmer** who cannot use the app themselves (use the "+ List for a farmer" button, choose the farmer, item, price and stock, and it goes on sale immediately and the sale is credited to that farmer, exactly as if they had listed it); add the office's own stock with "+ Add department item"; approve photos farmers add to live listings; pull a listing from sale with a reason. Farmers can still list for themselves; the office listing on their behalf is an extra help, not a replacement.
- **Orders:** **approve every new order** before its seller is told about it. This is the first thing to do each day. Nothing reaches a farmer until you approve it, which is deliberate: it gives you the chance to ring them and check the produce is really there. Use **Not a real order** with a reason for an order that is not real; written-off orders stay on the record but leave every money report. A delivery marked done that never happened is corrected with **Undo delivery** on the seller's line, and an order can be written off even after it was delivered and paid.
- **Approvals:** the queue of changes waiting on the Primary Controller. Writing an order off, undoing a delivery, removing a farmer or a pincode, and changing any delivery charge can only be allowed by them. A Secondary Controller pressing one of those buttons files a request instead, and nothing changes until it is allowed. Decided requests stay on the list, so it doubles as the record of who asked and who agreed.
- **Farmers and Customers:** add or deactivate farmer accounts; set a farmer's **pickup address**, which decides the delivery charge on what they sell; reset a password for anyone who forgot theirs. Mark an office account as a **test account** so its orders stay out of the money reports.
- **Distance charges:** set what delivery costs over a given distance for farmers' produce.
- **Delivery areas:** manage which pincodes you deliver to.
- **Inventory:** see total live stock per item across farmers.
- **Reports:** the money ledger (every sale, department and farmer share), the payout sheet showing what to pay each farmer, and CSV export. Confirm cash or UPI collection with **Confirm payment** so it enters the ledger.

Farmers use the app to list produce, add photos, see orders assigned to them, show the department UPI QR at UPI deliveries, and mark deliveries done. **Farmers can also buy**, on the same terms as any customer, except that they cannot buy their own produce. Customers use the app to browse, save addresses, and order (Cash on Delivery or UPI at delivery for now).

> The full guide to using Eco-Shop, for the office, farmers and customers alike,
> is **[ECOSHOP-GUIDE.md](ECOSHOP-GUIDE.md)**, also supplied as
> **Eco-Shop Complete Guide.docx**. Give that to office staff rather than this
> document, which is about looking after the server.

---

## 12. Limitations and support

- There is no app store listing on either platform, by choice. Everyone installs from the web address (Section 8), which works on iPhone and Android alike.
- **Nothing alerts anyone if the site is attacked.** Failed logins are recorded and an account locks after five failures, but no one is watching. See [docs/security-audit.md](docs/security-audit.md).
- **The database backup has been restored as a test** (15 August 2026), so the recovery path is known to work. Repeat the rehearsal after any big change: [docs/restore-rehearsal.md](docs/restore-rehearsal.md).
- Online card or UPI prepayment needs the developer step in Section 10; cash and UPI at delivery work now.
- Initial setup, the app build, and Razorpay need a technical person; everything else is done from the dashboard.

For code-level help, the repository is `github.com/SNF1/ecoshop`. A developer can read this guide, `backend/.env.example` (every setting explained), and `render.yaml` (the deploy recipe).

---

*Prepared by GymBuddy India. Copyright 2026 GymBuddy India. All rights reserved. Eco-Shop is provided for the Makkaraparamba Agricultural Office, Department of Agriculture.*
