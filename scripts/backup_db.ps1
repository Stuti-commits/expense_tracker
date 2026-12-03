<#
Backs up the expense_tracker Postgres database with pg_dump.

Usage (from the project root):
    .\scripts\backup_db.ps1
    .\scripts\backup_db.ps1 -BackupDir "D:\db_backups" -KeepDays 30

It reads DATABASE_URL from .env, so no password is stored in this script.
#>
param(
    # Use the bin folder of the same Postgres version as your server (17).
    [string]$PgBin = "C:\Program Files\PostgreSQL\17\bin",
    [string]$BackupDir = (Join-Path $PSScriptRoot "..\backups"),
    [int]$KeepDays = 14
)

$ErrorActionPreference = "Stop"

$envFile = Join-Path $PSScriptRoot "..\.env"
$line = Get-Content $envFile | Where-Object { $_ -match '^\s*DATABASE_URL\s*=' } | Select-Object -First 1
if (-not $line) { throw "DATABASE_URL not found in .env" }
$dbUrl = ($line -split '=', 2)[1].Trim().Trim('"').Trim("'")

New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$file = Join-Path $BackupDir "expense_tracker_$stamp.dump"

# Custom format: compressed, and pg_restore can restore parts of it.
& "$PgBin\pg_dump.exe" --dbname="$dbUrl" --format=custom --no-owner --file="$file"
if ($LASTEXITCODE -ne 0) {
    if (Test-Path $file) { Remove-Item $file }
    throw "pg_dump failed (exit code $LASTEXITCODE)"
}

# Basic check: pg_restore must be able to read the file's table of contents.
& "$PgBin\pg_restore.exe" --list "$file" | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Backup file failed verification: $file" }

# Retention: delete dumps older than $KeepDays days.
Get-ChildItem $BackupDir -Filter "expense_tracker_*.dump" |
    Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$KeepDays) } |
    Remove-Item

$sizeKb = [math]::Round((Get-Item $file).Length / 1KB, 1)
Write-Host "Backup OK: $file ($sizeKb KB)"