# Полный бэкап БД MagicTech (Windows) - запасной путь мимо Django.
# Основной путь: manage.py run_scheduled_jobs (задание backup-full).
#   .\scripts\backup_full.ps1
param(
  [string]$DbName = "",
  [string]$DbUser = "",
  [string]$DbHost = "",
  [int]$DbPort = 0,
  [string]$BackupDir = "",
  [int]$KeepDays = 0,
  [string]$PgBin = ""
)
$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

# Подтянуть .env из корня проекта (DB_*, MAGTECH_*)
$EnvFile = Join-Path $ProjectRoot '.env'
if (Test-Path $EnvFile) {
  Get-Content $EnvFile | ForEach-Object {
    if ($_ -match '^\s*#' -or $_ -notmatch '=') { return }
    $k, $v = $_.Split('=', 2)
    $k = $k.Trim(); $v = $v.Trim().Trim('"').Trim("'")
    if (-not $k) { return }
    if ($null -ne [Environment]::GetEnvironmentVariable($k, 'Process')) { return }
    Set-Item -Path "Env:$k" -Value $v
  }
}

if (-not $DbName) { $DbName = if ($env:DB_NAME) { $env:DB_NAME } else { 'MagicTech' } }
if (-not $DbUser) { $DbUser = if ($env:DB_USER) { $env:DB_USER } else { 'postgres' } }
if (-not $DbHost) { $DbHost = if ($env:DB_HOST) { $env:DB_HOST } else { 'localhost' } }
if ($DbPort -le 0) { $DbPort = if ($env:DB_PORT) { [int]$env:DB_PORT } else { 5432 } }
if (-not $BackupDir) {
  $BackupDir = if ($env:MAGTECH_BACKUP_DIR) { $env:MAGTECH_BACKUP_DIR } else { Join-Path $ProjectRoot 'backups' }
}
if ($KeepDays -le 0) {
  $KeepDays = if ($env:MAGTECH_BACKUP_KEEP_DAYS) { [int]$env:MAGTECH_BACKUP_KEEP_DAYS } else { 30 }
}
if (-not $PgBin) {
  $candidates = @(
    'C:\Program Files\PostgreSQL\18\bin',
    'C:\Program Files\PostgreSQL\17\bin',
    'C:\Program Files\PostgreSQL\16\bin',
    'C:\Program Files\PostgreSQL\15\bin'
  )
  foreach ($c in $candidates) {
    if (Test-Path (Join-Path $c 'pg_dump.exe')) { $PgBin = $c; break }
  }
  if (-not $PgBin) { throw 'Не найден каталог bin PostgreSQL (pg_dump.exe). Укажите -PgBin.' }
}

$env:PGPASSWORD = if ($env:DB_PASSWORD) { $env:DB_PASSWORD } else { '1' }
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$file = Join-Path $BackupDir ("{0}_full_{1}.dump" -f $DbName, (Get-Date -Format 'yyyyMMdd_HHmmss'))
& "$PgBin\pg_dump.exe" -h $DbHost -p $DbPort -U $DbUser -d $DbName -F c -Z 6 -f $file
if ($LASTEXITCODE -ne 0) { throw "pg_dump завершился с кодом $LASTEXITCODE" }
(Get-FileHash $file -Algorithm SHA256).Hash | Out-File "$file.sha256"
& "$PgBin\pg_restore.exe" --list $file | Out-Null
Get-ChildItem $BackupDir -Filter "${DbName}_*.dump*" |
  Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$KeepDays) } |
  Remove-Item -Force
Write-Host "OK: $file"
