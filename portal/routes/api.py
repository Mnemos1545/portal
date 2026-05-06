from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from models import db, Note, Event, EventParticipant
from datetime import datetime, timedelta

api_bp = Blueprint('api', __name__)

# Notes API
@api_bp.route('/notes', methods=['GET'])
@login_required
def get_notes():
    notes = current_user.notes.all()
    return jsonify([{
        'id': n.id,
        'title': n.title,
        'content': n.content,
        'created_at': n.created_at.isoformat(),
        'file_url': f'/static/uploads/{n.file_path}' if n.file_path else None
    } for n in notes])

@api_bp.route('/notes', methods=['POST'])
@login_required
def create_note_api():
    data = request.get_json() or {}
    title = data.get('title')
    content = data.get('content')
    if not title:
        return jsonify({'error': 'Title required'}), 400
    note = Note(title=title, content=content, author=current_user)
    db.session.add(note)
    db.session.commit()
    return jsonify({'id': note.id, 'message': 'Note created'}), 201

@api_bp.route('/notes/<int:id>', methods=['DELETE'])
@login_required
def delete_note_api(id):
    note = Note.query.get_or_404(id)
    if note.author != current_user:
        return jsonify({'error': 'Forbidden'}), 403
    db.session.delete(note)
    db.session.commit()
    return jsonify({'message': 'Note deleted'})

# Events API
@api_bp.route('/events', methods=['GET'])
@login_required
def get_events():
    events = current_user.events.all()
    return jsonify([{
        'id': e.id,
        'title': e.title,
        'description': e.description,
        'datetime': e.datetime.isoformat(),
        'location': e.location,
        'reminder_minutes': e.reminder_minutes,
        'file_url': f'/static/uploads/{e.file_path}' if e.file_path else None
    } for e in events])

@api_bp.route('/events', methods=['POST'])
@login_required
def create_event_api():
    data = request.get_json() or {}
    title = data.get('title')
    datetime_str = data.get('datetime')
    if not title or not datetime_str:
        return jsonify({'error': 'Title and datetime required'}), 400
    try:
        event_datetime = datetime.fromisoformat(datetime_str)
    except ValueError:
        return jsonify({'error': 'Invalid datetime format'}), 400
    event = Event(
        title=title,
        description=data.get('description'),
        datetime=event_datetime,
        location=data.get('location'),
        reminder_minutes=data.get('reminder_minutes', 0),
        author=current_user
    )
    db.session.add(event)
    db.session.commit()
    return jsonify({'id': event.id, 'message': 'Event created'}), 201

@api_bp.route('/events/<int:id>', methods=['DELETE'])
@login_required
def delete_event_api(id):
    event = Event.query.get_or_404(id)
    if event.author != current_user:
        return jsonify({'error': 'Forbidden'}), 403
    db.session.delete(event)
    db.session.commit()
    return jsonify({'message': 'Event deleted'})

# ===== Браузерные уведомления =====
@api_bp.route('/notifications/upcoming', methods=['GET'])
@login_required
def get_upcoming_notifications():
    """Возвращает список событий, для которых пора показать браузерное уведомление"""
    now = datetime.now()
    as_participant = EventParticipant.query.filter_by(user_id=current_user.id, status='accepted').subquery()
    events_as_participant = Event.query.join(as_participant, Event.id == as_participant.c.event_id).filter(
        Event.reminder_minutes > 0,
        Event.browser_notification_sent == False,
        Event.datetime <= now + timedelta(hours=1)
    )
    events_as_author = Event.query.filter_by(user_id=current_user.id).filter(
        Event.reminder_minutes > 0,
        Event.browser_notification_sent == False,
        Event.datetime <= now + timedelta(hours=1)
    )
    events = events_as_participant.union(events_as_author).all()
    result = []
    for event in events:
        reminder_time = event.datetime - timedelta(minutes=event.reminder_minutes)
        if now >= reminder_time:
            result.append({
                'id': event.id,
                'title': event.title,
                'datetime': event.datetime.strftime('%Y-%m-%d %H:%M'),
                'location': event.location
            })
            event.browser_notification_sent = True
            db.session.commit()
    return jsonify(result)

@api_bp.route('/notifications/mark_shown', methods=['POST'])
@login_required
def mark_notification_shown():
    data = request.get_json()
    event_id = data.get('event_id')
    if not event_id:
        return jsonify({'error': 'event_id required'}), 400
    event = Event.query.get_or_404(event_id)
    if event.author != current_user:
        return jsonify({'error': 'Forbidden'}), 403
    event.browser_notification_sent = True
    db.session.commit()
    return jsonify({'message': 'marked'})