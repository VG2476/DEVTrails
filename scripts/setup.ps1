# One command to start everything on Windows. Safe to run again.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
docker info *> $null
if ($LASTEXITCODE -ne 0) { Write-Host "Please start Docker Desktop first."; exit 1 }
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
function New-Secret([int]$size) {
  $letters = [char[]]"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
  $bytes = New-Object byte[] $size
  $source = [System.Security.Cryptography.RandomNumberGenerator]::Create(); $source.GetBytes($bytes)
  -join ($bytes | ForEach-Object { $letters[$_ % $letters.Length] })
}
$lines = [System.Collections.ArrayList]@(Get-Content .env)
foreach ($key in "MYSQL_ROOT_PASSWORD","MYSQL_PASSWORD","REDIS_PASSWORD","REPLICATION_PASSWORD","APP_SECRET","ADMIN_PASSWORD","DEMO_PASSWORD","WEBHOOK_SECRET") {
  $current = ($lines | Where-Object { $_ -like "$key=*" } | Select-Object -Last 1) -replace "^$key=", ""
  if (-not $current -or $current -eq "change-me") {
    $size = if ($key -eq "APP_SECRET") { 48 } else { 20 }
    $lines = [System.Collections.ArrayList]@($lines | Where-Object { $_ -notlike "$key=*" })
    [void]$lines.Add("$key=$(New-Secret $size)")
  }
}
[System.IO.File]::WriteAllText((Join-Path (Get-Location) ".env"), (($lines -join "`n") + "`n"))
New-Item -ItemType Directory -Force backups | Out-Null
docker compose build -q
if ($LASTEXITCODE -ne 0) { exit 1 }
docker compose up -d --wait --wait-timeout 300 web api-1 api-2 worker-1 worker-2 scheduler-1 scheduler-2 mysql-standby backup
if ($LASTEXITCODE -ne 0) { exit 1 }
docker compose up -d standby-setup
Write-Host "GigKavach is running at http://localhost:8080"
Write-Host "Log in as admin@gigkavach.local. The password is ADMIN_PASSWORD in the .env file."
