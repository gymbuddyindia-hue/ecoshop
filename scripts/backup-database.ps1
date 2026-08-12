# Eco-Shop database backup.
#
# Writes a complete, restorable copy of the Neon database to a .sql file.
# Run this monthly, and always before any big change. See HANDOVER.md section 9.
#
#   .\backup-database.ps1
#       Prompts for the connection string and writes the backup to this folder.
#
#   .\backup-database.ps1 -OutputFolder D:\EcoShopBackups
#       Writes it somewhere else (a cloud-synced folder is a good choice).
#
#   .\backup-database.ps1 -Check
#       Only checks that the backup tool is installed. Changes nothing.
#
# The connection string contains the database password, so it is never written
# to disk or echoed to the screen by this script.

[CmdletBinding()]
param(
    [string]$ConnectionString,
    [string]$OutputFolder = $PSScriptRoot,
    [switch]$Check
)

$ErrorActionPreference = 'Stop'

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

if (-not $ConnectionString) {
    Write-Host ""
    Write-Host "Paste the Neon connection string (from the Render DATABASE_URL setting)."
    $secure = Read-Host -Prompt "Connection string" -AsSecureString
    $ConnectionString = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
        [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
}
if (-not $ConnectionString) { Write-Host "No connection string given." -ForegroundColor Red; exit 1 }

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
