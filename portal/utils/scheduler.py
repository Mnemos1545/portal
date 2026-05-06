from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timedelta
from models import Event, User, EventParticipant, db
from utils.telegram_bot import get_bot
import logging
import atexit

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()

def check_reminders(app):
    with app.app_context():
        try:
            now = datetime.now()
            time_window = now + timedelta(minutes=60)
            logger.info(f"🔍 Проверка напоминаний: сейчас {now.strftime('%Y-%m-%d %H:%M:%S')}")

            events = Event.query.filter(
                Event.datetime.between(now, time_window),
                Event.reminder_sent == False,
                Event.reminder_minutes > 0
            ).all()

            bot = get_bot()

            for event in events:
                reminder_time = event.datetime - timedelta(minutes=event.reminder_minutes)
                if now >= reminder_time - timedelta(minutes=1):
                    participant_entries = EventParticipant.query.filter_by(event_id=event.id, status='accepted').all()
                    user_ids = [p.user_id for p in participant_entries]
                    if event.user_id not in user_ids:
                        user_ids.append(event.user_id)
                    users = User.query.filter(User.id.in_(user_ids)).all()

                    for user in users:
                        if user.notification_method in ['telegram', 'both'] and user.telegram_chat_id and bot:
                            bot.send_reminder(user.telegram_chat_id, event.title, event.datetime, event.location)

                    event.reminder_sent = True
                    db.session.commit()
                    logger.info(f"✅ Напоминания для события {event.id} отправлены {len(users)} участникам")
        except Exception as e:
            logger.error(f"💥 Ошибка в планировщике: {e}", exc_info=True)

def start_scheduler(app):
    if not scheduler.running:
        scheduler.add_job(
            func=check_reminders,
            args=[app],
            trigger=IntervalTrigger(seconds=60),
            id='check_reminders',
            name='Check event reminders',
            replace_existing=True
        )
        scheduler.start()
        logger.info("✅ Планировщик напоминаний запущен")
        atexit.register(lambda: scheduler.shutdown())

def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown()
        logger.info("🛑 Планировщик остановлен")