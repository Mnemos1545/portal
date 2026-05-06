from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_user, logout_user, login_required, current_user
from models import db, User
from werkzeug.urls import url_parse
from werkzeug.utils import secure_filename
import os
import uuid

auth_bp = Blueprint('auth', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        if not username or not email or not password:
            flash('Please fill all fields.')
            return redirect(url_for('auth.register'))
        if User.query.filter_by(username=username).first():
            flash('Username already exists.')
            return redirect(url_for('auth.register'))
        if User.query.filter_by(email=email).first():
            flash('Email already registered.')
            return redirect(url_for('auth.register'))
        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful. Please log in.')
        return redirect(url_for('auth.login'))
    return render_template('auth/register.html')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user is None or not user.check_password(password):
            flash('Invalid username or password.')
            return redirect(url_for('auth.login'))
        login_user(user)
        next_page = request.args.get('next')
        if not next_page or url_parse(next_page).netloc != '':
            next_page = url_for('index')
        return redirect(next_page)
    return render_template('auth/login.html')

@auth_bp.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('index'))

@auth_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        telegram_chat_id = request.form.get('telegram_chat_id')
        current_user.telegram_chat_id = telegram_chat_id

        new_username = request.form.get('username')
        new_email = request.form.get('email')
        if new_username and new_username != current_user.username:
            if User.query.filter_by(username=new_username).first():
                flash('Это имя пользователя уже занято.')
                return redirect(url_for('auth.profile'))
            current_user.username = new_username
        if new_email and new_email != current_user.email:
            if User.query.filter_by(email=new_email).first():
                flash('Этот email уже используется.')
                return redirect(url_for('auth.profile'))
            current_user.email = new_email

        current_user.bio = request.form.get('bio', '')

        current_user.notification_method = request.form.get('notification_method', 'browser')
        current_user.show_events_to_friends = 'show_events_to_friends' in request.form
        current_user.allow_friend_adding = 'allow_friend_adding' in request.form
        current_user.allow_event_invites = 'allow_event_invites' in request.form

        file = request.files.get('avatar')
        if file and file.filename and allowed_file(file.filename):
            if current_user.avatar and current_user.avatar != 'default_avatar.png':
                old_path = os.path.join(current_app.config['UPLOAD_FOLDER'], current_user.avatar)
                if os.path.exists(old_path):
                    os.remove(old_path)
            filename = secure_filename(file.filename)
            unique = str(uuid.uuid4())
            name, ext = os.path.splitext(filename)
            new_filename = f"avatar_{current_user.id}_{unique}{ext}"
            file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], new_filename))
            current_user.avatar = new_filename

        db.session.commit()
        flash('Профиль обновлён.')
        return redirect(url_for('auth.profile'))

    return render_template('profile.html', user=current_user)