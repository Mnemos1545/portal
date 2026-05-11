from . import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, index=True, nullable=False)
    email = db.Column(db.String(120), unique=True, index=True)
    password_hash = db.Column(db.String(512))
    telegram_chat_id = db.Column(db.String(64), nullable=True)
    avatar = db.Column(db.String(300), nullable=True, default='default_avatar.png')
    bio = db.Column(db.Text, nullable=True, default='')
    is_elite = db.Column(db.Boolean, default=False)
    notification_method = db.Column(db.String(20), default='browser')
    show_events_to_friends = db.Column(db.Boolean, default=True)
    allow_friend_adding = db.Column(db.Boolean, default=True)
    allow_event_invites = db.Column(db.Boolean, default=True)
    timezone = db.Column(db.String(50), default='UTC')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    notes = db.relationship('Note', backref='author', lazy='dynamic', cascade='all, delete-orphan')
    events = db.relationship('Event', backref='author', lazy='dynamic', cascade='all, delete-orphan')

    friend_requests_sent = db.relationship('Friendship',
                                           foreign_keys='Friendship.user_id',
                                           backref='initiator', lazy='dynamic')
    friend_requests_received = db.relationship('Friendship',
                                               foreign_keys='Friendship.friend_id',
                                               backref='receiver', lazy='dynamic')
    event_invites = db.relationship('EventParticipant', backref='user', lazy='dynamic')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def is_friend_with(self, user):
        from .friendship import Friendship
        return Friendship.query.filter(
            ((Friendship.user_id == self.id) & (Friendship.friend_id == user.id)) |
            ((Friendship.user_id == user.id) & (Friendship.friend_id == self.id))
        ).filter(Friendship.status == 'accepted').first() is not None

    def has_pending_request_from(self, user):
        from .friendship import Friendship
        return Friendship.query.filter_by(user_id=user.id, friend_id=self.id, status='pending').first() is not None

    def __repr__(self):
        return f'<User {self.username}>'
