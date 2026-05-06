from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, User, Friendship
from utils.telegram_bot import get_bot
from sqlalchemy import or_, and_

friends_bp = Blueprint('friends', __name__, url_prefix='/friends')

@friends_bp.route('/')
@login_required
def list_friends():
    friendships = Friendship.query.filter(
        or_(
            and_(Friendship.user_id == current_user.id, Friendship.status == 'accepted'),
            and_(Friendship.friend_id == current_user.id, Friendship.status == 'accepted')
        )
    ).all()
    friends = []
    for f in friendships:
        if f.user_id == current_user.id:
            friends.append(User.query.get(f.friend_id))
        else:
            friends.append(User.query.get(f.user_id))

    incoming_requests = Friendship.query.filter_by(friend_id=current_user.id, status='pending').all()
    incoming = [(req, User.query.get(req.user_id)) for req in incoming_requests]

    outgoing_requests = Friendship.query.filter_by(user_id=current_user.id, status='pending').all()
    outgoing = [(req, User.query.get(req.friend_id)) for req in outgoing_requests]

    return render_template('friends/list.html',
                           friends=friends,
                           incoming=incoming,
                           outgoing=outgoing)

@friends_bp.route('/search', methods=['GET', 'POST'])
@login_required
def search():
    if request.method == 'POST':
        query = request.form.get('query')
        if not query:
            flash('Введите имя пользователя или email')
            return redirect(url_for('friends.search'))
        users = User.query.filter(
            or_(User.username.ilike(f'%{query}%'), User.email.ilike(f'%{query}%'))
        ).filter(User.id != current_user.id).limit(20).all()
        return render_template('friends/search.html', users=users, query=query)
    return render_template('friends/search.html', users=None)

@friends_bp.route('/send_request/<int:user_id>', methods=['POST'])
@login_required
def send_request(user_id):
    friend = User.query.get_or_404(user_id)
    if friend.id == current_user.id:
        flash('Нельзя добавить себя в друзья')
        return redirect(url_for('friends.search'))

    existing = Friendship.query.filter(
        or_(
            and_(Friendship.user_id == current_user.id, Friendship.friend_id == friend.id),
            and_(Friendship.user_id == friend.id, Friendship.friend_id == current_user.id)
        )
    ).first()
    if existing:
        if existing.status == 'accepted':
            flash('Вы уже друзья')
        elif existing.status == 'pending':
            if existing.user_id == current_user.id:
                flash('Заявка уже отправлена')
            else:
                flash('Этот пользователь уже отправил вам заявку. Примите её в разделе "Друзья".')
        elif existing.status == 'rejected':
            existing.status = 'pending'
            existing.user_id = current_user.id
            existing.friend_id = friend.id
            db.session.commit()
            flash('Заявка отправлена повторно')
    else:
        req = Friendship(user_id=current_user.id, friend_id=friend.id, status='pending')
        db.session.add(req)
        db.session.commit()
        flash('Заявка отправлена')

    if friend.telegram_chat_id and friend.notification_method in ['telegram', 'both']:
        bot = get_bot()
        if bot:
            accept_url = url_for('friends.accept_request', request_id=req.id, _external=True)
            decline_url = url_for('friends.decline_request', request_id=req.id, _external=True)
            text = f"🔔 У вас новый запрос в друзья от {current_user.username}!\n\n"
            text += f"Принять: {accept_url}\nОтклонить: {decline_url}"
            bot.send_message(friend.telegram_chat_id, text)

    return redirect(url_for('friends.list_friends'))

@friends_bp.route('/accept/<int:request_id>')
@login_required
def accept_request(request_id):
    req = Friendship.query.get_or_404(request_id)
    if req.friend_id != current_user.id or req.status != 'pending':
        flash('Некорректный запрос')
        return redirect(url_for('friends.list_friends'))
    req.status = 'accepted'
    db.session.commit()
    flash('Заявка принята!')
    initiator = User.query.get(req.user_id)
    if initiator.telegram_chat_id and initiator.notification_method in ['telegram', 'both']:
        bot = get_bot()
        if bot:
            bot.send_message(initiator.telegram_chat_id, f"✅ {current_user.username} принял(а) ваш запрос в друзья!")
    return redirect(url_for('friends.list_friends'))

@friends_bp.route('/decline/<int:request_id>')
@login_required
def decline_request(request_id):
    req = Friendship.query.get_or_404(request_id)
    if req.friend_id != current_user.id or req.status != 'pending':
        flash('Некорректный запрос')
        return redirect(url_for('friends.list_friends'))
    req.status = 'rejected'
    db.session.commit()
    flash('Заявка отклонена')
    initiator = User.query.get(req.user_id)
    if initiator.telegram_chat_id and initiator.notification_method in ['telegram', 'both']:
        bot = get_bot()
        if bot:
            bot.send_message(initiator.telegram_chat_id, f"❌ {current_user.username} отклонил(а) ваш запрос в друзья.")
    return redirect(url_for('friends.list_friends'))

@friends_bp.route('/remove/<int:friend_id>', methods=['POST'])
@login_required
def remove_friend(friend_id):
    friend = User.query.get_or_404(friend_id)
    friendship = Friendship.query.filter(
        or_(
            and_(Friendship.user_id == current_user.id, Friendship.friend_id == friend.id),
            and_(Friendship.user_id == friend.id, Friendship.friend_id == current_user.id)
        )
    ).filter(Friendship.status == 'accepted').first()
    if friendship:
        db.session.delete(friendship)
        db.session.commit()
        flash(f'{friend.username} удалён из друзей')
    else:
        flash('Ошибка')
    return redirect(url_for('friends.list_friends'))