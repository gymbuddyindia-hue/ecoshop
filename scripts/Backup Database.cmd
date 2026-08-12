@echo off
REM Eco-Shop database backup - just double-click this file.
REM
REM Wraps backup-database.ps1 so it runs whatever the machine's PowerShell
REM script policy is, and whether or not the project was downloaded from
REM GitHub (downloaded files are otherwise blocked by Windows).

cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0backup-database.ps1" %*

echo.
echo Press any key to close this window.
pause >nul
