from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

db = SQLAlchemy()
login_manager = LoginManager()

from .user import User
from .note import Note
from .event import Event
from .friendship import Friendship
from .event_participant import EventParticipant
from .notification import Notification

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))