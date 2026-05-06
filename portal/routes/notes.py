from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from models import db, Note
from werkzeug.utils import secure_filename
import os
import uuid

notes_bp = Blueprint('notes', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'txt', 'doc', 'docx'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@notes_bp.route('/')
@login_required
def list_notes():
    notes = current_user.notes.order_by(Note.created_at.desc()).all()
    return render_template('notes/list.html', notes=notes)

@notes_bp.route('/create', methods=['GET', 'POST'])
@login_required
def create_note():
    if request.method == 'POST':
        title = request.form.get('title')
        content = request.form.get('content')
        if not title:
            flash('Требуется заголовок.')
            return redirect(url_for('notes.create_note'))
        file = request.files.get('file')
        filename = None
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            unique = str(uuid.uuid4())
            name, ext = os.path.splitext(filename)
            filename = f"{name}_{unique}{ext}"
            file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], filename))
        note = Note(title=title, content=content, author=current_user, file_path=filename)
        db.session.add(note)
        db.session.commit()
        flash('Заметка создана.')
        return redirect(url_for('notes.list_notes'))
    return render_template('notes/form.html', note=None)

@notes_bp.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_note(id):
    note = Note.query.get_or_404(id)
    if note.author != current_user:
        flash('В доступе отказано.')
        return redirect(url_for('notes.list_notes'))
    if request.method == 'POST':
        note.title = request.form.get('title')
        note.content = request.form.get('content')
        file = request.files.get('file')
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            unique = str(uuid.uuid4())
            name, ext = os.path.splitext(filename)
            filename = f"{name}_{unique}{ext}"
            file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], filename))
            if note.file_path:
                old_path = os.path.join(current_app.config['UPLOAD_FOLDER'], note.file_path)
                if os.path.exists(old_path):
                    os.remove(old_path)
            note.file_path = filename
        db.session.commit()
        flash('Заметка изменена.')
        return redirect(url_for('notes.list_notes'))
    return render_template('notes/form.html', note=note)

@notes_bp.route('/<int:id>/delete', methods=['POST'])
@login_required
def delete_note(id):
    note = Note.query.get_or_404(id)
    if note.author != current_user:
        flash('В доступе отказано.')
        return redirect(url_for('notes.list_notes'))
    if note.file_path:
        file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], note.file_path)
        if os.path.exists(file_path):
            os.remove(file_path)
    db.session.delete(note)
    db.session.commit()
    flash('Заметка удалена.')
    return redirect(url_for('notes.list_notes'))