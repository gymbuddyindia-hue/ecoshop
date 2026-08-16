# Eco-Shop backups: the operator's guide

For **Sanin Nisar Fahad / GymBuddy India**, who runs the server. Not for the
department: they use Eco-Shop, they do not look after it. If they ever take the
server over, hand them this.

The whole job is three things: take a copy regularly, keep a copy somewhere that
is not your laptop, and prove once in a while that the copy still works.

---

## What the backup contains

Everything. There is one database and it holds the lot:

- Every account: controllers, farmers, customers, with names and mobile numbers
- Every delivery address
- Every listing, price and stock level
- Every order, and the money ledger behind it
- **Every produce photo**, which is why the file is about 22 MB rather than a
  few hundred kilobytes

There is nothing else to back up. The code is on GitHub, and the server can be
rebuilt from `render.yaml` in under an hour. The database is the only thing that
cannot be recreated.

That also means the backup file is as sensitive as the database itself. Anyone
holding it has every customer's phone number and address. Treat it like the
connection string.

---

## How often

| When | Why |
|---|---|
| **Monthly**, on a date you pick | The baseline. Diarise it. |
| **Before any deploy that changes the database** | Migrations that add columns are safe; anything that removes or rewrites them is not. |
| **Before touching anything in Neon or Render** | Especially resetting passwords or changing `DATABASE_URL`. |
| **After a busy stretch** | Say a market day, or the week the department onboards a batch of farmers. |

Monthly is a floor, not a target. The honest question is: **how much would it
hurt to lose everything since the last backup?** Right now the shop is small and
a month is tolerable. Once real orders are flowing daily, move to weekly.

Neon's own history can rewind the database by a day or so on the free plan,
which covers "I broke something ten minutes ago". It does not cover losing the
Neon account, and the window is short. It is not a substitute for this.

---

## Taking a backup

From the project folder:

```bash
pwsh -File scripts/backup-database.ps1
```

Or double-click `scripts\Backup Database.cmd` if you prefer.

1. It asks for the connection string. Paste the live one and press Enter.
   **Nothing appears on screen as you paste. That is deliberate.**
2. It writes `ecoshop-backup-YYYY-MM-DD.sql` to your **EcoShopBackups** folder
   inside your user folder, and tells you the full path.
3. Check the size. Around 22 MB is right today. **A file of a few kilobytes is
   not a backup**, it is a failure that printed the wrong word.

Straight to a cloud-synced folder, which is better because it gets the copy off
the machine without you remembering to:

```bash
pwsh -File scripts/backup-database.ps1 -OutputFolder D:/OneDrive/EcoShopBackups
```

### Where to get the connection string

**Render** is the one actually in use: render.com → the **ecoshop** service →
**Environment** → `DATABASE_URL` → eye icon to reveal → copy.

**Neon** gives the same value: console.neon.tech → project → **Dashboard** →
**Connection string** → Database `neondb`, **direct** (not pooled).

> Backups deliberately do not land in the project folder. A dump sitting inside
> the git working tree can be committed by accident, and it contains every phone
> number in the shop.

---

## Keeping the copies

**One copy is not a backup.** The rule is that the data survives losing any
single thing: your laptop, the Neon account, or the office.

- **Off the machine.** A cloud-synced folder (OneDrive, Google Drive) is the
  least effort, because it happens by itself.
- **Keep the last few.** Do not overwrite. If the newest backup turns out to
  contain corruption you did not notice, the one before it is what saves you.
  Six monthly files is under 150 MB.
- **Delete the very old ones** once a year. They are personal data about real
  villagers, and keeping them forever is not a kindness.

A reasonable shape:

```
D:/OneDrive/EcoShopBackups/
    ecoshop-backup-2026-08-15.sql
    ecoshop-backup-2026-09-15.sql
    ecoshop-backup-2026-10-15.sql
```

---

## Proving it works

A backup nobody has restored is a rumour. Rehearse it **once or twice a year**,
and after any big change to the database.

Full walkthrough: [restore-rehearsal.md](restore-rehearsal.md). In short: create
a scratch database on Neon called `ecoshop-rehearsal`, restore into that, count
the rows, then delete it.

```bash
pwsh -File scripts/restore-database.ps1
pwsh -File scripts/restore-database.ps1 -Verify
```

The restore script refuses to write over a database whose name does not look
like a scratch copy, so it cannot be pointed at live by accident.

**Rehearsal record:**

| Date | Restore took | Rows restored | Notes |
|---|---|---|---|
| 15 August 2026 | 109 seconds | 3 orders, 8 people, 6 listings | First rehearsal. Counts matched live. |

Add a row each time. The duration is the point: that is how long Eco-Shop is
down while you recover, and it is the only number in a backup plan that cannot
be guessed.

---

## Recovering, on the day

Do not improvise. The order matters.

1. **Take a backup of the broken database first**, even though it is broken.
   It costs a minute and it is the only copy of the state you are about to
   replace. If your assumption about what went wrong is mistaken, this is what
   lets you go back.
2. **Restore into a NEW database**, not over the top of the old one. Create one
   on Neon, restore into it, and check the row counts with `-Verify`.
3. **Point Render at it.** The **ecoshop** service → **Environment** →
   `DATABASE_URL` → replace the whole value → Save. Render redeploys itself.
4. **Check the site.** Sign in, open Orders, confirm the data looks right.

> When editing `DATABASE_URL`, select the entire old value and replace it.
> Editing in place can drop the `@ep-` in the middle, which produces a string
> that looks almost right and fails the deploy with an error that never mentions
> the URL.

Overwriting the live database in place is possible but rarely what you want:

```bash
pwsh -File scripts/restore-database.ps1 -BackupFile <file> -Live
```

It makes you type `overwrite neondb` in full first.

---

## What this does not protect against

Worth being clear, so nobody assumes more cover than exists.

- **Losing the Neon account itself.** Your local and cloud copies are the answer.
  That is the whole reason for keeping them off the platform.
- **Damage you do not notice for months.** If bad data is quietly written in
  March and you find out in July, every backup since March contains it. This is
  why keeping several matters more than keeping one perfect one.
- **Anything between the last backup and the failure.** Orders placed in that
  window are gone. That gap is exactly the interval you chose above, which is
  the real argument for backing up more often as the shop gets busier.

---

## Keeping the database from filling up with nothing

Every sign-in and every automatic token refresh writes a row that records the
login. Once that token has expired the row proves nothing, and on a free
database plan there is no reason to keep collecting them.

Eco-Shop clears the expired ones **every time the software is deployed**, so
normally there is nothing to do. The free hosting plan has no scheduler, which
is why it is tied to deploys rather than to a date.

If several months go by with no update to the software, open the service on
Render and click **Manual Deploy**. That runs the same clean-up. Once or twice
a year is plenty at this size.

Nothing about this touches orders, money or photos. It only removes expired
login tokens.

---

## The short version

- Monthly, and before anything risky: `pwsh -File scripts/backup-database.ps1`
- Send it to a cloud folder with `-OutputFolder`
- Keep the last several, delete the very old
- Rehearse a restore twice a year and write down how long it took
- Once or twice a year, if there has been no software update, click **Manual
  Deploy** on Render to clear out expired login tokens
- On the bad day: back up the broken one first, restore into a new database,
  then repoint Render
