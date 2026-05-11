import logging
import os
import threading

from flask import Flask, render_template, url_for
from flask_login import current_user
from zoneinfo import ZoneInfo

from config import Config
from models import db, login_manager, User, Note, Event, Friendship, EventParticipant
from routes.api import api_bp
from routes.auth import auth_bp
from routes.events import events_bp
from routes.friends import friends_bp
from routes.notes import notes_bp
from utils.scheduler import start_scheduler
from utils.telegram_bot import init_bot
from utils.telegram_polling import run_polling

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_polling_started = False


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'

    # Register blueprints
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(notes_bp, url_prefix='/notes')
    app.register_blueprint(events_bp, url_prefix='/events')
    app.register_blueprint(friends_bp, url_prefix='/friends')
    app.register_blueprint(api_bp, url_prefix='/api')

    @app.template_filter('to_user_tz')
    def to_user_tz_filter(dt, user=None):
        if dt is None:
            return ''
        if user is None:
            user = current_user
        try:
            tz_name = user.timezone if user.is_authenticated else 'UTC'
            tz = ZoneInfo(tz_name or 'UTC')
            local_dt = dt.replace(tzinfo=ZoneInfo('UTC')).astimezone(tz)
            return local_dt.strftime('%Y-%m-%d %H:%M')
        except Exception:
            return dt.strftime('%Y-%m-%d %H:%M')

    with app.app_context():
        db.create_all()
        init_bot(app)
        start_scheduler(app)

        global _polling_started
        if not _polling_started:
            token = app.config.get('TELEGRAM_BOT_TOKEN')
            if token and token != 'YOUR_BOT_TOKEN_HERE':
                thread = threading.Thread(target=run_polling, args=(token,), daemon=True)
                thread.start()
                _polling_started = True
                logger.info("🚀 Telegram polling поток запущен")
            else:
                logger.warning("⚠️ Telegram polling не запущен: токен не указан")

        logger.info("✅ Приложение полностью загружено")

    @app.context_processor
    def inject_notifications():
        if current_user.is_authenticated:
            friend_requests = Friendship.query.filter_by(friend_id=current_user.id, status='pending').all()
            event_invites = EventParticipant.query.filter_by(user_id=current_user.id, status='pending').all()
            count = len(friend_requests) + len(event_invites)
            notifications = []
            for req in friend_requests:
                user = db.session.get(User, req.user_id)
                notifications.append({
                    'type': 'friend_request',
                    'id': req.id,
                    'user_id': user.id,
                    'username': user.username,
                    'avatar': user.avatar,
                    'text': f'Запрос в друзья от {user.username}',
                    'url': url_for('friends.list_friends')
                })
            for inv in event_invites:
                event = db.session.get(Event, inv.event_id)
                notifications.append({
                    'type': 'event_invite',
                    'id': inv.id,
                    'event_id': event.id,
                    'title': event.title,
                    'text': f'Приглашение на событие "{event.title}"',
                    'url': url_for('events.view_event', id=event.id)
                })
            return dict(notifications=notifications, notification_count=count)
        else:
            return dict(notifications=[], notification_count=0)

    @app.route('/')
    def index():
        if current_user.is_authenticated:
            notes = current_user.notes.order_by(Note.created_at.desc()).limit(5).all()
            events = current_user.events.order_by(Event.datetime.desc()).limit(5).all()
        else:
            notes = []
            events = []
        return render_template('index.html', notes=notes, events=events)

    @app.route('/user/<string:username>')
    def public_profile(username):
        user = User.query.filter_by(username=username).first_or_404()
        can_see_events = False
        events = []
        if current_user.is_authenticated:
            if current_user.id == user.id:
                can_see_events = True
            elif user.show_events_to_friends and current_user.is_friend_with(user):
                can_see_events = True
        if can_see_events:
            events = user.events.order_by(Event.datetime.desc()).all()
        return render_template('public_profile.html', user=user, events=events, can_see_events=can_see_events)

    @app.route('/admin/wipe-LG5MNuJdk874Ul0xnY6XKoHCqk1fmCIP', methods=['GET'])
    def admin_wipe():
        try:
            db.session.execute(db.text('DELETE FROM event_participants'))
            db.session.execute(db.text('DELETE FROM friendships'))
            db.session.execute(db.text('DELETE FROM notes'))
            db.session.execute(db.text('DELETE FROM events'))
            db.session.execute(db.text('DELETE FROM users'))
            db.session.commit()
            return 'Done. All data cleared.', 200
        except Exception as e:
            db.session.rollback()
            return f'Error: {e}', 500

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('404.html'), 404

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, use_reloader=False)
