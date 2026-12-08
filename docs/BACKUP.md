# Регламент резервного копирования и восстановления

| Требование ТЗ | Реализация |
|---------------|-----------|
| Полный бэкап - ежедневно в ночное окно | задание `backup-full` (02:00) -> `pg_dump -Fc`; ОС: `scripts/backup_full.sh` / `.ps1` |
| Инкрементальный - каждые 4 часа | задание `backup-incremental` (транзакционные таблицы); физический - `scripts/backup_incremental.sh` (`pg_basebackup --incremental`, PostgreSQL 17+) |
| Справочники и конфигурации - при изменении схемы/релизе | задание `backup-schema` (схема + справочники) + запуск вручную перед `migrate` |
| Хранение >= 30 дней | задание `cleanup-backups`; хранятся последние N успешных full (`MAGTECH_BACKUP_KEEP_FULL`, по умолчанию 3) и последняя verified full; сиротские `.dump` тоже чистятся |
| Проверка restore >= 1 раз в месяц на тестовом контуре | задание `verify-restore`: контрольная сумма SHA-256, `pg_restore --list`, восстановление в `MagicTech_restore_test`, подсчет таблиц |
| RPO <= 15 минут | архив WAL: `scripts/postgresql-wal.conf` (`archive_timeout = 900`) |
| RTO <= 1 час | восстановление логической копии: минуты для БД до нескольких ГБ (замер выводит `restore.sh`) |

## Автоматика на Windows (обязательно один раз)

Django-задания уже в БД и включены. Их тикает `manage.py run_scheduled_jobs` **раз в минуту**.
Без задачи в Планировщике Windows бэкапы и ротация сами не стартуют.

1. PostgreSQL работает, в `.env` заданы `DB_*`, есть `venv` с зависимостями.
2. PowerShell **от имени администратора** из корня проекта:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup_windows_scheduler.ps1
```

3. Проверка:

```powershell
schtasks /Query /TN MagicTechJobs /V /FO LIST
.\venv\Scripts\python.exe manage.py run_scheduled_jobs --job backup-full
.\venv\Scripts\python.exe manage.py run_scheduled_jobs --job cleanup-backups
```

4. Лог тика: `logs\scheduled_jobs.log`. Снять задачу: `.\scripts\setup_windows_scheduler.ps1 -Uninstall`.

Внутри Django (панель `/panel/db/jobs/`):

| Код | Cron | Что делает |
|-----|------|------------|
| `backup-full` | `0 2 * * *` | полный dump в 02:00 |
| `backup-incremental` | `0 */4 * * *` | каждые 4 часа |
| `backup-schema` | `30 2 * * 1` | схема по понедельникам 02:30 |
| `cleanup-backups` | `0 6 * * *` | ротация старше `MAGTECH_BACKUP_KEEP_DAYS` (30) |
| `verify-restore` | `0 5 1 * *` | проверка restore 1-го числа 05:00 |

Опционально в `.env`: `MAGTECH_BACKUP_DIR`, `MAGTECH_BACKUP_KEEP_DAYS=30`, `MAGTECH_BACKUP_KEEP_FULL=3`, `PG_BIN`.

Запасной путь без Django: `.\scripts\backup_full.ps1` (читает `.env`, ищет PG 18/17/16).

## Процедура восстановления (демонстрация на защите)
1. Создать копию: панель -> "Бэкапы" -> "Полная" (или `scripts/backup_full.sh`).
2. Симулировать порчу: например, `DELETE FROM reviews;` в pgAdmin или удалить товар в панели.
3. Проверить копию: "Проверить restore" - восстановление в `MagicTech_restore_test` без влияния на рабочую БД.
4. Восстановить: "Восстановить..." (роль "Администратор БД", ввод имени БД + подтверждение) или
   `TARGET_DB=MagicTech scripts/restore.sh backups/<файл>.dump`. Восстановление идет одной транзакцией
   (`--single-transaction`): при ошибке рабочая БД остается прежней.
5. Убедиться, что данные вернулись; в аудите - записи `restore_started` / `restore_ok`.

## Point-in-time recovery (RPO <= 15 мин)
При включенном архиве WAL: восстановить последнюю физическую копию (`pg_combinebackup` для цепочки
инкрементов), задать `restore_command` и `recovery_target_time` в `postgresql.conf`, создать `recovery.signal`, запустить СУБД.

## Права
Бэкапы создает роль с правом `db.backup` (Администратор, Администратор БД), восстановление рабочей БД -
только `db.restore` (Администратор БД). Каждое обращение к контуру БД фиксируется в аудите (`db_access`);
вне режима разработки контур доступен только по HTTPS.
