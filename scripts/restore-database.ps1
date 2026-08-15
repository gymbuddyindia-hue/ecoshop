# Eco-Shop database restore, and the rehearsal of it.
#
# A backup nobody has restored is a rumour rather than a plan. This script is
# how you turn one into the other, and how you actually recover on the day
# something goes wrong. See HANDOVER.md section 9.
#
#   .\restore-database.ps1 -BackupFile .\ecoshop-backup-2026-08-15.sql
#       Prompts for the connection string of the database to restore INTO and
#       loads the backup into it.
#
#   .\restore-database.ps1 -Check
#       Only checks that the restore tool is installed. Changes nothing.
#
# SAFETY
# Restoring writes over whatever is already in the target database. To make it
# hard to do that to the live one by accident, this script refuses to run
# unless the target database name looks like a scratch copy (it contains
# "rehearsal", "scratch", "test", "restore" or "copy"), or you pass -Live and
# then type the words it asks for.
#
# Note a Neon BRANCH keeps the same database name as the branch it came from,
# so a branch does not pass this check. Create a separate database named
# ecoshop-rehearsal instead.
#
# The connection string contains the database password, so it is never written
# to disk or echoed to the screen.

[CmdletBinding()]
param(
    [string]$BackupFile,
    [string]$ConnectionString,
    [switch]$Live,
    [switch]$Check,
    [switch]$Verify
)

$ErrorActionPreference = 'Stop'

$scriptDir = $PSScriptRoot
if (-not $scriptDir) { $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path }
if (-not $scriptDir) { $scriptDir = (Get-Location).Path }

function Find-Psql {
    $onPath = Get-Command psql -ErrorAction SilentlyContinue
    if ($onPath) { return $onPath.Source }

    # Bundled with pgAdmin 4, or a full PostgreSQL install. Newest first.
    $candidates = @(
        "$env:LOCALAPPDATA\Programs\pgAdmin 4\runtime\psql.exe",
        "$env:ProgramFiles\pgAdmin 4\runtime\psql.exe",
        "${env:ProgramFiles(x86)}\pgAdmin 4\runtime\psql.exe"
    )
    $candidates += Get-ChildItem "$env:ProgramFiles\PostgreSQL\*\bin\psql.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | ForEach-Object { $_.FullName }

    foreach ($c in $candidates) { if ($c -and (Test-Path $c)) { return $c } }
    return $null
}

$psql = Find-Psql
if (-not $psql) {
    Write-Host "Could not find psql." -ForegroundColor Red
    Write-Host "It comes with pgAdmin 4. Install it with:" -ForegroundColor Yellow
    Write-Host "    winget install --id PostgreSQL.pgAdmin" -ForegroundColor Yellow
    exit 1
}
Write-Host "Using restore tool: $psql" -ForegroundColor DarkGray

if ($Check) {
    Write-Host "Restore tool found. Nothing was changed." -ForegroundColor Green
    exit 0
}

# --- Verify only ----------------------------------------------------------
# Counting rows by hand means typing a psql command with a connection string
# in it, and that string contains an '&' which PowerShell reads as an operator
# unless the whole thing is quoted. Passing it as a variable, as below, sidesteps
# the quoting entirely.
if ($Verify) {
    if (-not $ConnectionString) {
        Write-Host ""
        Write-Host "Paste the connection string of the database to COUNT." -ForegroundColor Cyan
        Write-Host "Nothing appears as you paste, which is normal." -ForegroundColor DarkGray
        $secure = Read-Host -AsSecureString "Connection string"
        $ConnectionString = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
            [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
    }
    if (-not $ConnectionString) {
        Write-Host "No connection string given." -ForegroundColor Red
        exit 1
    }

    $dbName = ''
    if ($ConnectionString -match '/([^/?]+)(\?|$)') { $dbName = $Matches[1] }
    Write-Host ""
    Write-Host "Counting rows in: $dbName" -ForegroundColor Cyan
    Write-Host ""

    $tables = @(
        @{ Label = 'Orders';    Table = 'orders_order' },
        @{ Label = 'People';    Table = 'accounts_user' },
        @{ Label = 'Listings';  Table = 'listings_listing' }
    )
    $any = $false
    foreach ($t in $tables) {
        $out = & $psql $ConnectionString --tuples-only --no-align `
            -c "select count(*) from $($t.Table);" 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Host ("  {0,-10} {1}" -f $t.Label, ($out | Select-Object -Last 1).Trim()) -ForegroundColor Green
            $any = $true
        } else {
            Write-Host ("  {0,-10} could not be read" -f $t.Label) -ForegroundColor Red
            Write-Host "    $out" -ForegroundColor DarkGray
        }
    }

    Write-Host ""
    if ($any) {
        Write-Host "Compare these with the live site. Close is fine; zero is not," -ForegroundColor Cyan
        Write-Host "unless your shop really is empty." -ForegroundColor Cyan
    } else {
        Write-Host "Nothing could be read. Either the connection string is wrong," -ForegroundColor Red
        Write-Host "or the restore did not actually put anything there." -ForegroundColor Red
        exit 1
    }
    exit 0
}

# --- The backup file ------------------------------------------------------
if (-not $BackupFile) {
    $found = Get-ChildItem (Join-Path $scriptDir 'ecoshop-backup-*.sql') -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($found) {
        $BackupFile = $found.FullName
        Write-Host "Using the newest backup in this folder:" -ForegroundColor DarkGray
        Write-Host "    $BackupFile" -ForegroundColor DarkGray
    }
}
if (-not $BackupFile -or -not (Test-Path $BackupFile)) {
    Write-Host "Backup file not found. Pass one with -BackupFile." -ForegroundColor Red
    exit 1
}

$sizeMb = [math]::Round((Get-Item $BackupFile).Length / 1MB, 2)
if ($sizeMb -eq 0) {
    Write-Host "That backup file is empty. It is not a backup. Take a new one." -ForegroundColor Red
    exit 1
}
Write-Host "Backup file: $BackupFile ($sizeMb MB)" -ForegroundColor DarkGray

# --- The target database --------------------------------------------------
if (-not $ConnectionString) {
    Write-Host ""
    Write-Host "Paste the connection string of the database to restore INTO." -ForegroundColor Cyan
    Write-Host "For a rehearsal this must NOT be your live database. On Neon," -ForegroundColor Cyan
    Write-Host "create a new empty database named 'ecoshop-rehearsal'." -ForegroundColor Cyan
    Write-Host "Nothing appears as you paste, which is normal." -ForegroundColor DarkGray
    $secure = Read-Host -AsSecureString "Connection string"
    $ConnectionString = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
        [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
}
if (-not $ConnectionString) {
    Write-Host "No connection string given. Nothing was changed." -ForegroundColor Red
    exit 1
}

# Pull the database name out of the connection string so the guard below has
# something to look at. Everything after the last '/' and before any '?'.
$dbName = ''
if ($ConnectionString -match '/([^/?]+)(\?|$)') { $dbName = $Matches[1] }
Write-Host "Target database: $dbName" -ForegroundColor DarkGray

$looksLikeScratch = $dbName -match '(?i)rehears|scratch|test|restore|copy'

if (-not $looksLikeScratch) {
    if (-not $Live) {
        Write-Host ""
        Write-Host "REFUSING TO RUN." -ForegroundColor Red
        Write-Host "The target database '$dbName' does not look like a scratch copy," -ForegroundColor Yellow
        Write-Host "and restoring writes over everything already in it." -ForegroundColor Yellow
        Write-Host ""
        Write-Host "For a rehearsal: on Neon, create a NEW DATABASE named" -ForegroundColor Yellow
        Write-Host "    ecoshop-rehearsal" -ForegroundColor Yellow
        Write-Host "and use its connection string. Note a Neon BRANCH keeps the same" -ForegroundColor Yellow
        Write-Host "database name, so a branch will be refused here too; make a" -ForegroundColor Yellow
        Write-Host "separate database rather than reaching for -Live." -ForegroundColor Yellow
        Write-Host "" 
        Write-Host "-Live is only for a real recovery, when the live data is already" -ForegroundColor Yellow
        Write-Host "lost and you mean to overwrite it." -ForegroundColor Yellow
        exit 1
    }
    Write-Host ""
    Write-Host "You are about to overwrite the LIVE database '$dbName'." -ForegroundColor Red
    Write-Host "Everything currently in it will be replaced by the backup." -ForegroundColor Red
    $typed = Read-Host "Type  overwrite $dbName  to continue"
    if ($typed -ne "overwrite $dbName") {
        Write-Host "Did not match. Nothing was changed." -ForegroundColor Green
        exit 1
    }
}

# --- Restore --------------------------------------------------------------
Write-Host ""
Write-Host "Restoring. This can take a few minutes." -ForegroundColor Cyan

$started = Get-Date
# ON_ERROR_STOP makes psql fail on the first problem instead of carrying on and
# leaving a half-restored database that looks like it worked.
& $psql $ConnectionString --set ON_ERROR_STOP=on --quiet --file $BackupFile
$code = $LASTEXITCODE
$elapsed = [math]::Round(((Get-Date) - $started).TotalSeconds)

Write-Host ""
if ($code -ne 0) {
    Write-Host "RESTORE FAILED after $elapsed seconds (exit code $code)." -ForegroundColor Red
    Write-Host "Do not treat this backup as usable until you know why." -ForegroundColor Red
    exit $code
}

Write-Host "Restore complete in $elapsed seconds." -ForegroundColor Green
Write-Host ""
Write-Host "Now check it actually holds your data. Run this and paste the SAME" -ForegroundColor Cyan
Write-Host "connection string you just used:" -ForegroundColor Cyan
Write-Host "    pwsh -File restore-database.ps1 -Verify" -ForegroundColor DarkGray
Write-Host ""
Write-Host "Write down today's date and how long it took. That is the rehearsal." -ForegroundColor Cyan
