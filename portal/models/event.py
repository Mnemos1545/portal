from . import db
from datetime import datetime

class Event(db.Model):
    __tablename__ = 'events'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    description = db.Column(db.Text)
    datetime = db.Column(db.DateTime)
    location = db.Column(db.String(200))
    reminder_minutes = db.Column(db.Integer, default=0)
    file_path = db.Column(db.String(300), nullable=True)
    reminder_sent = db.Column(db.Boolean, default=False)
    browser_notification_sent = db.Column(db.Boolean, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))

    participants = db.relationship('EventParticipant', backref='event', lazy='dynamic', cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Event {self.title}>'