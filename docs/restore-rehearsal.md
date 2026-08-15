# Rehearsing a database restore, A to Z

A backup nobody has restored is a rumour rather than a plan. This walks through
proving yours works, from finding the connection strings to cleaning up
afterwards. Allow about half an hour the first time.

Do this **once now**, and again after any big change. Nothing here touches the
live site.

---

## What you are about to do

Copy the live database to a file, load that file into a **separate scratch
database**, and check the data arrived. The live database is only ever read
from, never written to.

You need **two** connection strings, and confusing them is the one genuinely
dangerous mistake here:

| | Which database | Used for |
|---|---|---|
| **A. The live one** | `neondb` | Reading the backup out of |
| **B. The scratch one** | `ecoshop-rehearsal` | Writing the backup into |

String B does not exist yet. You create it in Step 2.

---

## Step 0: Install the tool, once per computer

The scripts need PostgreSQL's command line tools, which come with pgAdmin 4.

In PowerShell:

```bash
winget install --id PostgreSQL.pgAdmin
```

Then check both scripts can find what they need. From the project's `scripts`
folder:

```bash
pwsh -File backup-database.ps1 -Check
```

```bash
pwsh -File restore-database.ps1 -Check
```

Both should say the tool was found. Neither changes anything.

---

## Step 1: Get the live connection string (A)

You have two places to get it. They give the same value.

**From Render (easiest, and it is the one actually in use):**

1. Sign in at **render.com**.
2. Click the **ecoshop** web service.
3. Open the **Environment** tab on the left.
4. Find **`DATABASE_URL`**. Click the eye icon to reveal it, then copy it.

**From Neon (if Render is unavailable):**

1. Sign in at **console.neon.tech**.
2. Open the **ecoshop** project.
3. On the **Dashboard**, find the **Connection string** panel.
4. Set **Database** to `neondb` (that is the live one, despite the name) and
   choose the **direct** (unpooled) string, not the pooled one.
5. Copy it.

It looks like:

```
postgresql://neondb_owner:PASSWORD@ep-something-123456.us-west-2.aws.neon.tech/neondb?sslmode=require
```

> That string contains the database password. Anyone who has it can read every
> order, every phone number and the whole money ledger. Do not paste it into
> chat, email or a document. The scripts never write it to disk.

---

## Step 2: Create the scratch database (B)

In the Neon console:

1. Open the **ecoshop** project.
2. In the left menu, click **Databases**.
3. Click **New Database**.
4. **Name it `ecoshop-rehearsal`.** The name matters: the restore script refuses
   to run unless the target name looks like a scratch copy, which is what stops
   it being pointed at your live data by accident.
5. Owner can stay as the default role.
6. Click **Create**.

Now get its connection string:

1. Go back to the project **Dashboard**.
2. In the **Connection string** panel, change the **Database** dropdown from
   `neondb` to **`ecoshop-rehearsal`**.
3. Copy that string. This is **B**.

> **Do not use a Neon branch for this.** A branch keeps the same database name
> as the branch it came from, so the safety check cannot tell it apart from
> live, and it will be refused. Create a separate database as above.

Check you have two different strings. They should differ at the end, after the
last `/`: one ends `/neondb`, the other `/ecoshop-rehearsal`.

---

## Step 3: Take a fresh backup

Open the project's `scripts` folder and **double-click `Backup Database.cmd`**.

1. It asks for a connection string. Paste **A** (the live one) and press Enter.
   **Nothing appears on screen as you paste. That is deliberate, not a fault.**
2. Wait. It says **Backup complete** and tells you where it wrote the file.
   By default that is your **EcoShopBackups** folder inside your user
   folder, deliberately outside the project: a dump of every phone number
   and order should not sit inside the code repository, where a careless
   commit can pick it up.
3. Press a key to close.

To send it straight to a cloud-synced folder instead, which gets it off this
machine without anyone having to remember:

```bash
pwsh -File backup-database.ps1 -OutputFolder D:/OneDrive/EcoShopBackups
```

If it says **FAILED**, stop. Do not treat the file as a backup. The usual causes
are a mistyped connection string or no internet.

Look at the file size. A real backup of a working shop is not a few bytes. If it
is nearly empty, something went wrong.

---

## Step 4: Restore into the scratch database

In PowerShell, from the `scripts` folder:

```bash
pwsh -File restore-database.ps1
```

1. It picks the newest backup in the folder automatically and shows you which.
2. It asks for the connection string to restore **into**. Paste **B**, the
   `ecoshop-rehearsal` one. Again, nothing appears as you paste.
3. It restores, then prints how long it took.

**If it refuses to run**, read the message. It means the target name did not look
like a scratch copy, which almost always means you pasted **A** by mistake. That
refusal just saved your live data. Go back to Step 2.

**If it says RESTORE FAILED**, the backup is not usable. That is exactly what
this exercise exists to discover, and far better to learn now. Note the error and
take a fresh backup.

---

## Step 5: Check the data actually arrived

This is the step people skip, and it is the one that matters. A restore into an
empty database can report success and leave you with nothing.

From the `scripts` folder:

```bash
pwsh -File restore-database.ps1 -Verify
```

Paste the **same connection string B** you just restored into. It counts the
rows and prints something like:

```
Counting rows in: ecoshop-rehearsal

  Orders     13
  People     24
  Listings   31
```

Compare those with the live site: the Orders page and the Customers page should
show roughly the same counts. Roughly, not exactly, because orders may have been
placed between the backup and now.

**Zero rows, when your shop is not empty, means the restore did not work.**

This mode only reads. It cannot change anything, so it is safe to run against
any database, including the live one if you want something to compare against.

> **Why not just type a `psql` command?** Because the connection string contains
> an `&`, and PowerShell treats that as an operator unless the whole string is
> wrapped in double quotes, which is easy to forget and gives a confusing
> "ampersand is not allowed" error. `psql` is also usually not on the PATH, so
> the command fails a second way even when the quoting is right. `-Verify`
> avoids both: it finds the tool itself and passes the string as a variable,
> which PowerShell does not re-parse.

---

## Step 6: Write it down, then clean up

**Record three things**, somewhere the department can find them:

- Today's date.
- How long the restore took.
- The row counts you saw.

The duration is the real result. On the day something goes wrong, that is how
long Eco-Shop is down for, and knowing it in advance is the difference between a
plan and a hope.

Then **delete the `ecoshop-rehearsal` database** in the Neon console, so nobody
later mistakes it for something in use.

Keep the backup file. Copy it somewhere off that computer: a cloud drive or an
external disk. A backup that only exists on the machine that dies is not a
backup.

---

## What to do on the real bad day

Two ways, depending on what happened.

**If the data is damaged but the database still exists**, the safest route is
the same as the rehearsal: restore into a *new* database, check it, then point
Render at it.

1. Restore into a fresh database as above.
2. In Render, open the **ecoshop** service, **Environment**, and change
   `DATABASE_URL` to the new database's connection string. **Select the whole
   old value and replace it**, then check the new one still contains `@ep-` in
   the middle. Losing those few characters to a stray selection produces a
   string that looks almost right and fails the deploy with an error that does
   not mention the URL at all.
3. Save. Render redeploys automatically. The site comes back on the restored
   data.

This is safer because the damaged database is left untouched, so you can still
go back to it if the backup turns out to be older than you thought.

**Only if you specifically mean to overwrite the live database in place:**

```bash
pwsh -File restore-database.ps1 -BackupFile ecoshop-backup-YYYY-MM-DD.sql -Live
```

It will make you type `overwrite neondb` in full first. That friction is
deliberate. Everything currently in that database is replaced.

**Before doing anything destructive on the bad day, take a backup of the broken
database anyway.** It costs a minute and it is the only copy of whatever state
you are about to replace.

---

## If you only need to undo a recent mistake

Neon keeps a short history that can rewind the database to an earlier point in
time, typically only the last day or so on the free plan. For something noticed
quickly, that is faster than a restore. Look for **Restore** or **Time Travel**
in the Neon console.

It does not replace your own backups: it will not help if the Neon account
itself is lost, and the window is short.
