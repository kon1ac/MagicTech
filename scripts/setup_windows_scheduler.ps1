# Установка Планировщика задач Windows для регламента MagicTech.
# Запускать из PowerShell ОТ ИМЕНИ АДМИНИСТРАТОРА:
#   Set-ExecutionPolicy -Scope Process Bypass
#   cd "...\MagicTech"
#   .\scripts\setup_windows_scheduler.ps1
#
# Что ставит:
#   MagicTechJobs  - каждую минуту: manage.py run_scheduled_jobs
#     (backup-full 02:00, incremental каждые 4ч, cleanup-backups 06:00, ...)
#
# Снять:
#   .\scripts\setup_windows_scheduler.ps1 -Uninstall

param(
    [switch]$Uninstall,
    [string]$TaskName = 'MagicTechJobs'
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Python = Join-Path $ProjectRoot 'venv\Scripts\python.exe'
$Manage = Join-Path $ProjectRoot 'manage.py'
$Wrapper = Join-Path $PSScriptRoot 'run_scheduled_jobs.cmd'

if (-not (Test-Path $Python)) {
    throw "Не найден venv: $Python. Сначала создайте окружение и pip install -r requirements.txt"
}
if (-not (Test-Path $Manage)) {
    throw "Не найден manage.py: $Manage"
}

function Remove-TaskIfExists([string]$Name) {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'SilentlyContinue'
    cmd /c "schtasks /Delete /TN `"$Name`" /F >nul 2>&1"
    $ErrorActionPreference = $prev
}

if ($Uninstall) {
    Remove-TaskIfExists $TaskName
    Write-Host "Удалено задание: $TaskName"
    exit 0
}

# cmd-обертка: рабочая папка проекта + лог
$LogDir = Join-Path $ProjectRoot 'logs'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$LogFile = Join-Path $LogDir 'scheduled_jobs.log'
@"
@echo off
cd /d "$ProjectRoot"
"$Python" "$Manage" run_scheduled_jobs >> "$LogFile" 2>&1
"@ | Set-Content -Path $Wrapper -Encoding ASCII

# Удаляем старое задание, если было
Remove-TaskIfExists $TaskName

# Каждую минуту от текущего пользователя (нужен вход в Windows)
$tr = "`"$Wrapper`""
$create = cmd /c "schtasks /Create /TN `"$TaskName`" /SC MINUTE /MO 1 /TR $tr /RL LIMITED /F"
if ($LASTEXITCODE -ne 0) {
    throw "Не удалось создать задание '$TaskName'. Запустите PowerShell от имени администратора. Вывод: $create"
}

Write-Host ""
Write-Host "OK: задание '$TaskName' создано (каждую минуту)."
Write-Host "  Проект:  $ProjectRoot"
Write-Host "  Лог:     $LogFile"
Write-Host "  Ручной прогон: $Python $Manage run_scheduled_jobs"
Write-Host "  Конкретное:    $Python $Manage run_scheduled_jobs --job backup-full"
Write-Host ""
Write-Host "Расписание внутри Django (панель /panel/db/jobs/):"
Write-Host "  backup-full         0 2 * * *     полный бэкап в 02:00"
Write-Host "  backup-incremental  0 */4 * * *   каждые 4 часа"
Write-Host "  backup-schema       30 2 * * 1    схема по понедельникам 02:30"
Write-Host "  cleanup-backups     0 6 * * *     ротация старше 30 дней в 06:00"
Write-Host "  verify-restore      0 5 1 * *     проверка restore 1-го числа 05:00"
Write-Host ""
Write-Host "Проверьте задание: schtasks /Query /TN $TaskName /V /FO LIST"
