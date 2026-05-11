from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from models import db, Event, User, Friendship, EventParticipant
from werkzeug.utils import secure_filename
import os
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
from utils.telegram_bot import get_bot

events_bp = Blueprint('events', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'txt', 'doc', 'docx'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def local_to_utc(naive_dt, tz_name):
    tz = ZoneInfo(tz_name or 'UTC')
    utc = ZoneInfo('UTC')
    return naive_dt.replace(tzinfo=tz).astimezone(utc).replace(tzinfo=None)

def utc_to_local(naive_dt, tz_name):
    tz = ZoneInfo(tz_name or 'UTC')
    return naive_dt.replace(tzinfo=ZoneInfo('UTC')).astimezone(tz)

@events_bp.route('/')
@login_required
def list_events():
    as_participant = EventParticipant.query.filter_by(user_id=current_user.id, status='accepted').subquery()
    events_as_participant = Event.query.join(as_participant, Event.id == as_participant.c.event_id)
    events_as_author = current_user.events
    events = events_as_author.union(events_as_participant).order_by(Event.datetime.desc()).all()
    return render_template('events/list.html', events=events)

@events_bp.route('/<int:id>')
@login_required
def view_event(id):
    event = Event.query.get_or_404(id)
    if event.author != current_user:
        participant = EventParticipant.query.filter_by(event_id=event.id, user_id=current_user.id, status='accepted').first()
        if not participant and not (event.author.show_events_to_friends and current_user.is_friend_with(event.author)):
            flash('У вас нет доступа к этому событию')
            return redirect(url_for('events.list_events'))
    participants = EventParticipant.query.filter_by(event_id=event.id, status='accepted').all()
    participant_users = [User.query.get(p.user_id) for p in participants]
    pending = EventParticipant.query.filter_by(event_id=event.id, status='pending').all()
    pending_users = [User.query.get(p.user_id) for p in pending]
    is_invited = any(p.user_id == current_user.id for p in pending)
    invite_id = None
    if is_invited:
        invite = next((p for p in pending if p.user_id == current_user.id), None)
        if invite:
            invite_id = invite.id
    return render_template('events/view.html', event=event, participants=participant_users, pending=pending_users, is_invited=is_invited, invite_id=invite_id)

@events_bp.route('/create', methods=['GET', 'POST'])
@login_required
def create_event():
    friendships = Friendship.query.filter(
        ((Friendship.user_id == current_user.id) | (Friendship.friend_id == current_user.id)) &
        (Friendship.status == 'accepted')
    ).all()
    friends = []
    for f in friendships:
        if f.user_id == current_user.id:
            friend = User.query.get(f.friend_id)
        else:
            friend = User.query.get(f.user_id)
        if friend and friend.allow_event_invites is True:
            friends.append(friend)

    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        datetime_str = request.form.get('datetime')
        location = request.form.get('location')
        reminder_minutes = request.form.get('reminder_minutes', 0, type=int)

        if not title or not datetime_str:
            flash('Требуются заголовок и дата.')
            return redirect(url_for('events.create_event'))
        try:
            event_datetime_local = datetime.fromisoformat(datetime_str)
            event_datetime = local_to_utc(event_datetime_local, current_user.timezone)
        except (ValueError, Exception):
            flash('Неверный формат даты. Используйте ГГГГ-ММ-ДД ЧЧ:ММ')
            return redirect(url_for('events.create_event'))

        file = request.files.get('file')
        filename = None
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            unique = str(uuid.uuid4())
            name, ext = os.path.splitext(filename)
            filename = f"{name}_{unique}{ext}"
            file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], filename))

        event = Event(
            title=title,
            description=description,
            datetime=event_datetime,
            location=location,
            reminder_minutes=reminder_minutes,
            author=current_user,
            file_path=filename
        )
        db.session.add(event)
        db.session.flush()

        selected_friends = request.form.getlist('friends')
        bot = get_bot()
        for friend_id in selected_friends:
            friend = User.query.get(friend_id)
            if friend and current_user.is_friend_with(friend) and friend.allow_event_invites is True:
                existing = EventParticipant.query.filter_by(event_id=event.id, user_id=friend.id).first()
                if not existing:
                    participant = EventParticipant(event_id=event.id, user_id=friend.id, status='pending')
                    db.session.add(participant)
                    if friend.telegram_chat_id and friend.notification_method in ['telegram', 'both'] and bot:
                        accept_url = url_for('events.accept_invite', invite_id=participant.id, _external=True)
                        decline_url = url_for('events.decline_invite', invite_id=participant.id, _external=True)
                        friend_local = utc_to_local(event_datetime, friend.timezone)
                        text = f"📅 {current_user.username} приглашает вас на событие «{event.title}».\n\n"
                        text += f"Время: {friend_local.strftime('%Y-%m-%d %H:%M')}\n"
                        text += f"Место: {event.location or 'не указано'}\n\n"
                        text += f"Принять: {accept_url}\nОтклонить: {decline_url}"
                        bot.send_message(friend.telegram_chat_id, text)

        db.session.commit()
        flash('Событие создано.')
        return redirect(url_for('events.list_events'))

    return render_template('events/form.html', event=None, friends=friends)

@events_bp.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_event(id):
    event = Event.query.get_or_404(id)
    if event.author != current_user:
        flash('В доступе отказано.')
        return redirect(url_for('events.list_events'))

    friendships = Friendship.query.filter(
        ((Friendship.user_id == current_user.id) | (Friendship.friend_id == current_user.id)) &
        (Friendship.status == 'accepted')
    ).all()
    friends = []
    for f in friendships:
        if f.user_id == current_user.id:
            friend = User.query.get(f.friend_id)
        else:
            friend = User.query.get(f.user_id)
        if friend and friend.allow_event_invites is True:
            existing = EventParticipant.query.filter_by(event_id=event.id, user_id=friend.id).first()
            if not existing:
                friends.append(friend)

    if request.method == 'POST':
        event.title = request.form.get('title')
        event.description = request.form.get('description')
        datetime_str = request.form.get('datetime')
        event.location = request.form.get('location')
        event.reminder_minutes = request.form.get('reminder_minutes', 0, type=int)
        try:
            event_datetime_local = datetime.fromisoformat(datetime_str)
            event.datetime = local_to_utc(event_datetime_local, current_user.timezone)
        except (ValueError, Exception):
            flash('Неверный формат даты.')
            return redirect(url_for('events.edit_event', id=id))

        file = request.files.get('file')
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            unique = str(uuid.uuid4())
            name, ext = os.path.splitext(filename)
            filename = f"{name}_{unique}{ext}"
            file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], filename))
            if event.file_path:
                old_path = os.path.join(current_app.config['UPLOAD_FOLDER'], event.file_path)
                if os.path.exists(old_path):
                    os.remove(old_path)
            event.file_path = filename

        selected_friends = request.form.getlist('friends')
        bot = get_bot()
        for friend_id in selected_friends:
            friend = User.query.get(friend_id)
            if friend and current_user.is_friend_with(friend) and friend.allow_event_invites is True:
                existing = EventParticipant.query.filter_by(event_id=event.id, user_id=friend.id).first()
                if not existing:
                    participant = EventParticipant(event_id=event.id, user_id=friend.id, status='pending')
                    db.session.add(participant)
                    if friend.telegram_chat_id and friend.notification_method in ['telegram', 'both'] and bot:
                        accept_url = url_for('events.accept_invite', invite_id=participant.id, _external=True)
                        decline_url = url_for('events.decline_invite', invite_id=participant.id, _external=True)
                        friend_local = utc_to_local(event.datetime, friend.timezone)
                        text = f"📅 {current_user.username} приглашает вас на событие «{event.title}».\n\n"
                        text += f"Время: {friend_local.strftime('%Y-%m-%d %H:%M')}\n"
                        text += f"Место: {event.location or 'не указано'}\n\n"
                        text += f"Принять: {accept_url}\nОтклонить: {decline_url}"
                        bot.send_message(friend.telegram_chat_id, text)

        db.session.commit()
        flash('Событие изменено.')
        return redirect(url_for('events.list_events'))

    event_datetime_local = utc_to_local(event.datetime, current_user.timezone).strftime('%Y-%m-%d %H:%M') if event.datetime else ''
    return render_template('events/form.html', event=event, event_datetime=event_datetime_local, friends=friends)

@events_bp.route('/<int:id>/delete', methods=['POST'])
@login_required
def delete_event(id):
    event = Event.query.get_or_404(id)
    if event.author != current_user:
        flash('В доступе отказано.')
        return redirect(url_for('events.list_events'))
    if event.file_path:
        file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], event.file_path)
        if os.path.exists(file_path):
            os.remove(file_path)
    db.session.delete(event)
    db.session.commit()
    flash('Событие удалено.')
    return redirect(url_for('events.list_events'))

@events_bp.route('/<int:id>/participants')
@login_required
def manage_participants(id):
    event = Event.query.get_or_404(id)
    if event.author != current_user:
        flash('Доступ запрещён')
        return redirect(url_for('events.list_events'))

    friendships = Friendship.query.filter(
        ((Friendship.user_id == current_user.id) | (Friendship.friend_id == current_user.id)) &
        (Friendship.status == 'accepted')
    ).all()
    friends = []
    for f in friendships:
        if f.user_id == current_user.id:
            friend = User.query.get(f.friend_id)
        else:
            friend = User.query.get(f.user_id)
        if friend and friend.allow_event_invites is True:
            existing = EventParticipant.query.filter_by(event_id=event.id, user_id=friend.id).first()
            if not existing:
                friends.append(friend)

    participants = EventParticipant.query.filter_by(event_id=event.id, status='accepted').all()
    participant_users = [User.query.get(p.user_id) for p in participants]
    invited = EventParticipant.query.filter_by(event_id=event.id, status='pending').all()
    invited_users = [User.query.get(p.user_id) for p in invited]

    return render_template('events/participants.html', event=event, friends=friends, participants=participant_users, invited=invited_users)

@events_bp.route('/<int:id>/invite', methods=['POST'])
@login_required
def invite_participant(id):
    event = Event.query.get_or_404(id)
    if event.author != current_user:
        flash('Доступ запрещён')
        return redirect(url_for('events.list_events'))

    user_id = request.form.get('user_id')
    user = User.query.get_or_404(user_id)

    if not current_user.is_friend_with(user):
        flash('Можно приглашать только друзей')
        return redirect(url_for('events.manage_participants', id=id))
    if user.allow_event_invites is not True:
        flash('Этот пользователь не разрешает приглашения')
        return redirect(url_for('events.manage_participants', id=id))

    existing = EventParticipant.query.filter_by(event_id=event.id, user_id=user.id).first()
    if existing:
        flash('Пользователь уже приглашён')
        return redirect(url_for('events.manage_participants', id=id))

    invite = EventParticipant(event_id=event.id, user_id=user.id, status='pending')
    db.session.add(invite)
    db.session.commit()

    bot = get_bot()
    if user.telegram_chat_id and user.notification_method in ['telegram', 'both'] and bot:
        accept_url = url_for('events.accept_invite', invite_id=invite.id, _external=True)
        decline_url = url_for('events.decline_invite', invite_id=invite.id, _external=True)
        user_local = utc_to_local(event.datetime, user.timezone)
        text = f"📅 {current_user.username} приглашает вас на событие «{event.title}».\n\n"
        text += f"Время: {user_local.strftime('%Y-%m-%d %H:%M')}\n"
        text += f"Место: {event.location or 'не указано'}\n\n"
        text += f"Принять: {accept_url}\nОтклонить: {decline_url}"
        bot.send_message(user.telegram_chat_id, text)

    flash('Приглашение отправлено')
    return redirect(url_for('events.manage_participants', id=id))

@events_bp.route('/invite/<int:invite_id>/accept')
@login_required
def accept_invite(invite_id):
    invite = EventParticipant.query.get_or_404(invite_id)
    if invite.user_id != current_user.id or invite.status != 'pending':
        flash('Некорректное приглашение')
        return redirect(url_for('index'))
    invite.status = 'accepted'
    db.session.commit()
    flash('Вы приняли участие в событии!')
    event = Event.query.get(invite.event_id)
    bot = get_bot()
    if event.author.telegram_chat_id and event.author.notification_method in ['telegram', 'both'] and bot:
        bot.send_message(event.author.telegram_chat_id, f"✅ {current_user.username} принял приглашение на событие «{event.title}».")
    return redirect(url_for('events.view_event', id=invite.event_id))

@events_bp.route('/invite/<int:invite_id>/decline')
@login_required
def decline_invite(invite_id):
    invite = EventParticipant.query.get_or_404(invite_id)
    if invite.user_id != current_user.id or invite.status != 'pending':
        flash('Некорректное приглашение')
        return redirect(url_for('index'))
    invite.status = 'declined'
    db.session.commit()
    flash('Вы отказались от участия')
    event = Event.query.get(invite.event_id)
    bot = get_bot()
    if event.author.telegram_chat_id and event.author.notification_method in ['telegram', 'both'] and bot:
        bot.send_message(event.author.telegram_chat_id, f"❌ {current_user.username} отклонил приглашение на событие «{event.title}».")
    return redirect(url_for('index'))
