# Going live: ecoshopkerala.com and the Play Store

Two separate jobs that are often confused. The domain can be done today. The
Play Store cannot, because of a testing period Google imposes on new personal
developer accounts. Do the domain first, then start the Play testing clock as
early as possible, because that clock is the real launch date.

Current live address: `https://ecoshop-jxk1.onrender.com`

---

## Part 1: point ecoshopkerala.com at the server

Everything (API, dashboard, admin, privacy policy) is served from one Django
service on one origin, so there is only one domain to point and nothing to
rebuild in the dashboard.

### Step 1: add the domain in Render (do this first)

Render has to know about the domain before it will answer for it, and it needs
to be added first so the TLS certificate is issued as soon as DNS resolves.

1. Open the `ecoshop` service in the Render dashboard.
2. Go to **Settings**, then **Custom Domains**, then **Add Custom Domain**.
3. Enter `ecoshopkerala.com`. Render automatically adds `www.ecoshopkerala.com`
   and redirects it to the root.
4. Render then shows the DNS records it expects. Use those values if they differ
   from the ones below.

### Step 2: add the DNS records at Namecheap

Namecheap: **Domain List**, then **Manage** next to ecoshopkerala.com, then the
**Advanced DNS** tab.

Delete any existing `A` record for `@`, any `CNAME` for `www`, and Namecheap's
default **URL Redirect** or **CNAME** parking records, or they will fight with
these. Also delete any `AAAA` records: Render has no IPv6 address, and an AAAA
record left behind makes the site fail for some visitors only, which is a
miserable thing to debug.

| Type | Host | Value | TTL |
|---|---|---|---|
| A Record | `@` | `216.24.57.1` | 1 min |
| CNAME Record | `www` | `ecoshop-jxk1.onrender.com.` | 1 min |

Set TTL to 1 minute while setting up so mistakes are cheap to correct. Raise it
to Automatic once the site is confirmed working.

### Step 3: wait, then verify in Render

DNS usually propagates in minutes with a 1 minute TTL, but allow a few hours.
Render's Custom Domains page shows each domain as verified and issues a
certificate on its own. Do not move on until both domains show as verified with
a certificate.

Check from a terminal:

```bash
nslookup ecoshopkerala.com
```

### Step 4: update the server's environment variables

Django refuses requests for hostnames it does not recognise, so the new domain
must be declared or the site returns a 400 error. In Render, open the `ecoshop`
service, go to **Environment**, and set:

| Key | Value |
|---|---|
| `DJANGO_ALLOWED_HOSTS` | `ecoshopkerala.com,www.ecoshopkerala.com,localhost,127.0.0.1` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://ecoshopkerala.com,https://www.ecoshopkerala.com` |

Saving these restarts the service. Both are read at
[backend/config/settings.py:40](../backend/config/settings.py) and
[backend/config/settings.py:331](../backend/config/settings.py).

Leave `CORS_ALLOWED_ORIGINS` alone. The dashboard is served from the same origin
as the API and the Android app is native, so nothing makes a cross-origin
browser request.

The old `ecoshop-jxk1.onrender.com` address keeps working: Render injects it as
`RENDER_EXTERNAL_HOSTNAME` and the settings file trusts it automatically. That
is useful, because the currently published app still points there.

### Step 5: check it

- `https://ecoshopkerala.com` shows the dashboard login page
- `https://www.ecoshopkerala.com` redirects to the root domain
- `https://ecoshopkerala.com/privacy/` shows the privacy policy
- `https://ecoshopkerala.com/admin/login/` shows the Django admin login
- `http://ecoshopkerala.com` upgrades to https

### Step 6: rebuild the app against the new domain

The published app has the server address compiled into it, so it does not
follow the domain change on its own. From the `android` folder:

```bash
./gradlew bundleRelease -PapiBaseUrl=https://www.ecoshopkerala.com/
```

**Use the canonical host, and check which one it is before building.** As set
up, `ecoshopkerala.com` returns a 301 redirect to `www.ecoshopkerala.com`, so
`www` is canonical here. Pointing the app at the apex instead looks harmless in
a browser but breaks the app, for two reasons:

- OkHttp, which the app uses for networking, **strips the `Authorization`
  header when a redirect crosses to a different host**. The apex and the www
  host are different hosts, so every signed-in request would arrive without its
  token and come back 401.
- A 301 can turn a POST into a GET depending on the client, which would break
  login and order placement specifically.

Neither failure shows up when testing the site in a browser, only in the app,
so it is worth confirming with a redirect check before shipping a build:

```bash
curl -s -o /dev/null -w "%{http_code} -> %{redirect_url}\n" https://ecoshopkerala.com/
```

If that prints `200` with no redirect, the apex is canonical and the app should
point there instead.

Until that build is published and installed, existing installs keep talking to
the onrender.com address. Keep that address working. Do not delete the Render
service or rename it.

---

## Part 2: the Play Store

### The thing that decides your launch date

The Play Console screenshot shows a **personal** developer account. Google
requires personal accounts **created after 13 November 2023** to run a closed
test with at least **12 testers who stay opted in for 14 continuous days**
before the account may even apply for production access. Then the production
application itself is reviewed, which takes days more.

**Check the account creation date first.** Personal accounts created on or
before 13 November 2023 are exempt and can publish straight to production, as
are organisation accounts. If this account is older than that date, everything
in this section stops applying and you can go straight to production.

If it does apply, note that the 14 day clock does not start when you create the
test. It starts only once the release is approved **and** the twelfth tester has
opted in, and it resets if the count drops below 12. The practical effect: the
earliest realistic public launch is roughly **three weeks from the day you get
12 testers actually opted in**, and every day spent recruiting pushes that back
by a day. Finding 12 real people who install and stay opted in is usually the
slowest part of the whole launch, so start it now, before the listing is
polished.

If the account can be registered as an **organisation** instead (the department
is a government body, so this may genuinely apply), the 12 tester requirement
does not apply. That is worth investigating before starting the testing clock,
because it could remove the entire delay. It requires a D-U-N-S number and
verification, which itself takes time.

### "Unsafe app blocked" when installing the APK by hand

Play Protect showed a tester "This app was built for an older version of
Android and doesn't include the latest privacy protections."

This is not a virus warning and nothing about the app is actually unsafe. It is
Google's target API level check. Play Protect warns whenever an app's
`targetSdkVersion` is 2 or more levels below the API level of the device it is
being installed on. Google's own example: a device on Android 13 (API 33) warns
for anything targeting API 31 or lower.

All three APKs previously handed out target API 34:

| File | versionCode | targetSdk |
|---|---|---|
| `Eco-Shop-v0.1.apk` | 1 | 34 |
| `Eco-Shop-v0.2.apk` | 2 | 34 |
| `ecoshop-debug.apk` | 1 | 34 |

On a phone running Android 16 (API 36) the threshold is targetSdk 34 and below,
so every one of those files trips the warning. The tester's phone is new enough
to hit it.

Raising the app to targetSdk 36 puts it above the threshold and the warning
stops. That is the same change Google Play requires by 31 August 2026, so one
fix settles both problems. `Eco-Shop-v0.3.apk` targets 36 and can be handed out
in place of v0.2.

Distributing through the Play Store removes this class of friction entirely,
because store installs are not sideloads. Passing APK files around should be a
temporary measure for testing, not the plan for reaching farmers.

### Before uploading

- **Target API level.** Google rejects new submissions below API 36 from
  **31 August 2026**, about two weeks away. This has been fixed in the repo (see
  the changes note below), so build a fresh AAB rather than uploading
  `Eco-Shop-v0.2.aab`, which targets API 34 and will be rejected.
- **Privacy policy URL.** Use `https://ecoshopkerala.com/privacy/` once the
  domain resolves. Update the effective date in
  [backend/templates/privacy.html](../backend/templates/privacy.html), which
  currently reads 10 July 2026.
- **Play App Signing.** Accept it when offered. Google then holds the final
  signing key and `android/ecoshop-release.jks` becomes only the upload key.
  Back up the .jks file and its password anyway: losing it means you cannot
  upload updates, even though Google holds the signing key.

### Order of work

1. Create the app in Play Console (name Eco-Shop, category Shopping, free).
2. Complete the app content declarations: privacy policy, data safety, content
   rating, target audience, government app declaration if applicable.
3. Upload the new AAB to a **closed testing** track and recruit 12 testers.
4. Let the 14 day clock run. Fix whatever testers report during it.
5. Apply for production access, then submit for review.

### After Play App Signing is set up (optional)

If you later want `https://ecoshopkerala.com` links to open in the app rather
than a browser, copy the SHA-256 fingerprint from Play Console under **Setup**,
then **App signing**, and set these on the Render service:

| Key | Value |
|---|---|
| `TWA_PACKAGE_NAME` | `com.ecoshop.farmer` |
| `TWA_SHA256_FINGERPRINTS` | the SHA-256 from Play Console, comma separated if more than one |

Use the fingerprint of the **app signing key**, not the upload key. Getting
those two confused is the usual reason this silently fails. Served from
[backend/apps/filestore/assetlinks.py](../backend/apps/filestore/assetlinks.py).

---

## Two things worth deciding before launch

**The free Render tier sleeps.** After about 15 minutes of no traffic the
service stops, and the next request takes 30 to 50 seconds to wake it. That is
tolerable for a pilot with a handful of users. On a public store listing, a
first-time user who taps the app and waits 50 seconds on a blank screen
concludes it is broken and uninstalls. Consider the cheapest paid Render tier
before the listing goes public, not after.

**Keystore password in the clear.** `CRITICAL INFO.txt` holds the release
keystore password in plain text at the repo root. It is correctly gitignored and
has never been committed, so this is not an exposure, but it does sit unencrypted
on the machine next to the .jks file it protects. Anyone with the folder has
both halves. Consider moving it into a password manager.
