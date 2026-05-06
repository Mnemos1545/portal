# MyPortal

Социальный портал с заметками, событиями, друзьями и Telegram-уведомлениями.

## Run & Operate

- **Run**: `bash portal/start.sh`
- **Entry point**: `portal/app.py` (Flask app factory `create_app()`)
- **Required env vars**: `SECRET_KEY`, `DATABASE_URL` (PostgreSQL или SQLite по умолчанию), `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`

## Stack

- Python 3.11, Flask 2.3.2, Flask-SQLAlchemy 3.0.5, Flask-Login 0.6.2
- Gunicorn 21.2.0 (production server)
- APScheduler 3.10.4 (напоминания о событиях)
- python-telegram-bot 20.0 (Telegram-бот)
- SQLite (dev) / PostgreSQL (prod via DATABASE_URL)

## Where things live

- `portal/app.py` — app factory, blueprints, контекст-процессоры
- `portal/config.py` — конфигурация (SECRET_KEY, DB, Telegram)
- `portal/models/` — SQLAlchemy модели (User, Note, Event, Friendship, EventParticipant, Notification)
- `portal/routes/` — blueprints: auth, notes, events, friends, api
- `portal/utils/` — scheduler.py, telegram_bot.py, telegram_polling.py
- `portal/templates/` — Jinja2 шаблоны
- `portal/static/` — статика (uploads и пр.)

## Architecture decisions

- Gunicorn с 1 воркером (`-w 1`) чтобы Telegram-поллинг и APScheduler запускались ровно один раз
- Telegram-поллинг запускается в daemon-потоке с собственным event loop (asyncio), без signal handlers
- Приложение использует app factory pattern для совместимости с gunicorn

## Product

- Регистрация / авторизация пользователей
- Заметки с тегами
- События с напоминаниями (через APScheduler + Telegram)
- Система друзей (запросы, подтверждение)
- Публичные профили
- Telegram-бот для получения chat_id и уведомлений

## Gotchas

- При `DATABASE_URL` (PostgreSQL) нужен `psycopg2-binary`
- Gunicorn должен запускаться с `-w 1` — иначе scheduler и polling стартуют в каждом воркере
