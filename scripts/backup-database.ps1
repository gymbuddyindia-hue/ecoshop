# Eco-Shop database backup.
#
# Writes a complete, restorable copy of the Neon database to a .sql file.
# Run this monthly, and always before any big change. See HANDOVER.md section 9.
#
#   .\backup-database.ps1
#       Prompts for the connection string and writes the backup to
#       %USERPROFILE%\EcoShopBackups.
#
#   .\backup-database.ps1 -OutputFolder D:\EcoShopBackups
#       Writes it somewhere else. A cloud-synced folder is the best choice,
#       because it gets the copy off this machine automatically.
#
# Backups deliberately do NOT go next to this script. A dump sitting inside
# the project folder is one careless 'git add' away from being committed, and
# it holds every phone number, address and order in the shop.
#
#   .\backup-database.ps1 -Check
#       Only checks that the backup tool is installed. Changes nothing.
#
# The connection string contains the database password, so it is never written
# to disk or echoed to the screen by this script.

[CmdletBinding()]
param(
    [string]$ConnectionString,
    [string]$OutputFolder,
    [switch]$Check
)

$ErrorActionPreference = 'Stop'

# Resolve the script's own folder, with fallbacks so this still works however
# the script is launched.
$scriptDir = $PSScriptRoot
if (-not $scriptDir) { $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path }
if (-not $scriptDir) { $scriptDir = (Get-Location).Path }

function Find-PgDump {
    # 1. Already on PATH.
    $onPath = Get-Command pg_dump -ErrorAction SilentlyContinue
    if ($onPath) { return $onPath.Source }

    # 2. Bundled with pgAdmin 4, or a full PostgreSQL install. Newest first, so
    #    the dump tool is at least as new as the server it talks to.
    #    pgAdmin installs per-user by default, so check LOCALAPPDATA first.
    $candidates = @(
        "$env:LOCALAPPDATA\Programs\pgAdmin 4\runtime\pg_dump.exe",
        "$env:ProgramFiles\pgAdmin 4\runtime\pg_dump.exe",
        "${env:ProgramFiles(x86)}\pgAdmin 4\runtime\pg_dump.exe"
    )
    $candidates += Get-ChildItem "$env:ProgramFiles\PostgreSQL\*\bin\pg_dump.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | Select-Object -ExpandProperty FullName

    foreach ($c in $candidates) {
        if ($c -and (Test-Path $c)) { return $c }
    }
    return $null
}

$pgDump = Find-PgDump
if (-not $pgDump) {
    Write-Host "Could not find pg_dump." -ForegroundColor Red
    Write-Host "Install pgAdmin 4 (it includes the backup tool):" -ForegroundColor Yellow
    Write-Host "    winget install --id PostgreSQL.pgAdmin" -ForegroundColor Yellow
    exit 1
}

Write-Host "Backup tool: $pgDump"
& $pgDump --version

if ($Check) {
    Write-Host "Check only. Nothing was backed up." -ForegroundColor Green
    exit 0
}

# Where the connection string is remembered, so it only has to be entered once.
# Git-ignored: it contains the database password.
$urlFile = Join-Path $scriptDir 'database-url.txt'

function Clean-ConnectionString([string]$value) {
    # Connection strings never contain spaces or line breaks. Copying from a web
    # page often picks up both (the text is displayed wrapped), which silently
    # truncates the value, so strip all whitespace rather than trust the paste.
    if ($null -eq $value) { return '' }
    return ($value -replace '\s', '')
}

function Test-ConnectionString([string]$value) {
    if ($value -notmatch '^postgres(ql)?://') {
        Write-Host "That does not look like a connection string - it must start with postgresql://" -ForegroundColor Red
        return $false
    }
    if ($value -notmatch '@' -or $value -notmatch '\.') {
        Write-Host "That connection string looks incomplete (no server address)." -ForegroundColor Red
        Write-Host "Tip: use the 'Copy snippet' button rather than selecting the text by hand." -ForegroundColor Yellow
        return $false
    }
    return $true
}

if (-not $ConnectionString -and (Test-Path $urlFile)) {
    $ConnectionString = Clean-ConnectionString (Get-Content $urlFile -Raw)
    if ($ConnectionString) { Write-Host "Using the saved connection string ($urlFile)." }
}

if (-not $ConnectionString) {
    Write-Host ""
    Write-Host "First time setup: paste the connection string." -ForegroundColor Cyan
    Write-Host "Get it from Render > ecoshop > Environment > DATABASE_URL, or from Neon"
    Write-Host "using the 'Copy snippet' button (do NOT select the text by hand - it"
    Write-Host "wraps onto several lines and you will only copy part of it)."
    Write-Host ""
    $ConnectionString = Clean-ConnectionString (Read-Host -Prompt "Connection string")
}

if (-not $ConnectionString) { Write-Host "No connection string given." -ForegroundColor Red; exit 1 }
if (-not (Test-ConnectionString $ConnectionString)) { exit 1 }

# Offer to remember it so future backups are a single double-click.
if (-not (Test-Path $urlFile)) {
    # Skip the question when there is nobody to answer it (scheduled task).
    $save = 'n'
    try { $save = Read-Host -Prompt "Remember this so you do not have to paste it again? (y/n)" } catch { }
    if ($save -match '^(y|yes)$') {
        Set-Content -Path $urlFile -Value $ConnectionString -NoNewline -Encoding ascii
        Write-Host "Saved to $urlFile (this file is git-ignored; keep it private)." -ForegroundColor Green
    }
}

if (-not $OutputFolder) { $OutputFolder = Join-Path $env:USERPROFILE 'EcoShopBackups' }
if (-not (Test-Path $OutputFolder)) { New-Item -ItemType Directory -Path $OutputFolder | Out-Null }
$stamp  = Get-Date -Format 'yyyy-MM-dd'
$target = Join-Path $OutputFolder "ecoshop-backup-$stamp.sql"

Write-Host "Backing up to $target ..."
# --no-owner / --no-privileges keep the dump restorable into a fresh database
# whose role names differ from this one's.
& $pgDump --no-owner --no-privileges --file $target $ConnectionString

if ($LASTEXITCODE -ne 0) {
    Write-Host "Backup FAILED (exit $LASTEXITCODE). Nothing to rely on - fix this before trusting it." -ForegroundColor Red
    exit $LASTEXITCODE
}

$sizeMb = [math]::Round((Get-Item $target).Length / 1MB, 2)
Write-Host ""
Write-Host "Backup complete: $target ($sizeMb MB)" -ForegroundColor Green
Write-Host "Keep a copy somewhere other than this computer (cloud drive or external disk)."
