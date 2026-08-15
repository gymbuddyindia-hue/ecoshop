# Security audit, 14 August 2026

Worked through a seven-point pre-release checklist (authorization, client trust,
rate limiting, supply chain, logging, secrets, backups) against the whole
codebase. The checklist was written for Next.js and Supabase apps, so items were
translated where they did not map: Supabase row level security has no equivalent
here, and Django REST Framework's per-request querysets do the same job.

Most items were already satisfied. This records what was checked, what was
found, and what is still open, so the next person does not have to redo it.

## Fixed in this pass

**Four high severity npm vulnerabilities**, including a CSRF bypass in
`react-router` 7.12 to 7.18, which ships inside the PWA. Resolved with
`npm audit fix`, re-audited to zero, and the dashboard was rebuilt to confirm
nothing broke. The react-router advisory is scoped to RSC mode and this
dashboard is a Vite SPA, so it was probably not reachable, but the fix cost
nothing.

**No dependency automation.** There was no `.github` directory, so no Dependabot
and no CI. Nobody remembers to run `npm audit` weekly after a handover, so the
job now belongs to a robot: [.github/dependabot.yml](../.github/dependabot.yml)
covers npm, pip and Gradle.

**Content type echoed back on the public photo endpoint.**
[filestore/views.py](../backend/apps/filestore/views.py) served
`StoredFile.content_type`, which is whatever the uploading client claimed. A
file can satisfy Pillow's image check and be valid HTML at the same time (a
"polyglot"), and these files are served from the same origin as the dashboard,
where the login token lives. The existing Content Security Policy already
blocked the inline script, so this was one layer deep rather than open, but
depending on a single control is the thing the checklist warns about.

Now only four real image types are ever claimed, everything else is served as
`application/octet-stream`, and the response carries `nosniff` plus a
locked-down CSP of its own. SVG is deliberately excluded: it reads as an image
to a person and as a script host to a browser. Covered by 5 tests.

**Blanket rate limits.** Only endpoints that named a throttle scope were
limited, which meant login and signup were protected and everything else was
not. Added `anon` (60/min) and `user` (300/min) defaults in
[settings.py](../backend/config/settings.py), both overridable by environment
variable. High enough that no real shopper meets one, low enough that a script
cannot sit on the API overnight.

## Checked and already sound

**Authorization.** Every queryset is scoped to the requester, so there is no ID
to swap: orders and fulfilments filter on the signed-in user, notifications on
`recipient`, addresses on `customer`, the ledger is controller only, and
`MeView` returns `request.user` rather than taking an id at all. Listings go
further and enforce ownership per object in `has_object_permission`.

**Client trust.** `approved_price` is not in the listing write serializer, so a
farmer can only propose a price and never set one. Delivery charges are computed
on the server from the saved pincode. Checkout takes no price from the client.
Signup has no `role` field and calls `create_customer`, so nobody can register
themselves as a farmer or a controller. Fulfilment updates run against a field
whitelist.

**Login hardening.** Rate limited, five failures locks the account for fifteen
minutes, and bad number, bad password and lockout all return the same message so
there is nothing to enumerate. Failures are logged with a masked phone number.

**Secrets.** Nothing sensitive in the built bundle that browsers download, and
the only environment file ever added to git history is `.env.example`. The
keystore password file and the real `.env` are correctly ignored and were never
committed.

**Service worker.** [sw.js](../backend/templates/sw.js) explicitly refuses to
cache `/api/`, so no personal data is written to the device. This matters more
now that the PWA is the delivery route: shared and borrowed phones are normal in
the village.

**Token storage.** The dashboard keeps its JWT in `localStorage`, which is only
safe while no attacker script can run on the origin. That is held up by the CSP
(`script-src 'self'`, no `unsafe-inline`) and, now, by the photo endpoint fix
above. Access tokens are short lived and refresh tokens rotate.

## Still open, and not fixable in code

**Nothing is watching the logs.** The checklist asks whether an attack happening
right now would wake anyone up. It would not. Failed logins are logged well, but
no alerting exists. Sentry, or any log alert on a spike of failed logins, is a
signup-and-configure job.

**~~The backup has never been restored.~~ Closed, 15 August 2026.** Rehearsed
against a scratch Neon database (`ecoshop-rehearsal`) and verified by row count.
`scripts/restore-database.ps1` now exists, refuses to write over a database that
does not look like a scratch copy, and has a read-only `-Verify` mode for
checking the result. The procedure is
[docs/restore-rehearsal.md](restore-rehearsal.md).

Repeat it after any big change, and keep recording how long it takes: that
number is the recovery time, and it is the only part of a backup plan that
cannot be guessed.

**One account, one password, no recovery by the user.** Controllers reset
farmer passwords by hand. That is a reasonable fit for a village deployment, but
it means a compromised controller account is the whole system. Worth keeping the
controller list short.
