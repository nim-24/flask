from flask import Blueprint, flash, g, redirect, render_template, request, url_for
import sqlite3
from werkzeug.exceptions import abort
from flaskr.auth import login_required
from flaskr.db import get_db

bp = Blueprint('blog', __name__)

@bp.route('/')
def index():
    db = get_db()
    posts = db.execute(
        'SELECT p.id, title, body, created, author_id, username'
        ' FROM post p JOIN user u ON p.author_id = u.id'
        ' ORDER BY created DESC'
    ).fetchall()
    for post in posts:
        post['tags'] = db.execute('SELECT t.title FROM tags t JOIN post_tags pt ON t.id = pt.tag_id WHERE pt.post_id = ?', (post['id'],)).fetchall()
    return render_template('blog/index.html', posts=posts, post_count=len(posts))

@bp.route('/create', methods=('GET', 'POST'))
@login_required
def create():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        body = request.form.get('body', '')
        tag_titles = list(dict.fromkeys(t.strip() for t in request.form.get('tags', '').split(',') if t.strip()))
        if not title:
            flash('Заголовок обязателен.', 'error')
            return render_template('blog/create.html'), 400
        db = get_db()
        try:
            cursor = db.execute('INSERT INTO post (title, body, author_id) VALUES (?, ?, ?)',
                               (title, body, g.user['id']))
            post_id = cursor.lastrowid
            for tag_title in tag_titles:
                db.execute('INSERT OR IGNORE INTO tags (title) VALUES (?)', (tag_title,))
                tag_id = db.execute('SELECT id FROM tags WHERE title = ?', (tag_title,)).fetchone()['id']
                db.execute('INSERT INTO post_tags (post_id, tag_id) VALUES (?, ?)', (post_id, tag_id))
            db.commit()
        except sqlite3.Error:
            db.rollback()
            flash('Не удалось сохранить пост.', 'error')
            return render_template('blog/create.html'), 400
        return redirect(url_for('blog.index'))
    return render_template('blog/create.html')

def get_post(id, check_author=True):
    post = get_db().execute(
        'SELECT p.id, title, body, created, author_id, username FROM post p JOIN user u ON p.author_id = u.id WHERE p.id = ?', (id,)
    ).fetchone()
    if post is None:
        abort(404, f"Post id {id} doesn't exist.")
    if check_author and post['author_id'] != g.user['id']:
        abort(403)
    return post

@bp.route('/<int:id>/delete', methods=('POST',))
@login_required
def delete(id):
    get_post(id)
    db = get_db()
    db.execute('DELETE FROM post_tags WHERE post_id = ?', (id,))
    db.execute('DELETE FROM post WHERE id = ?', (id,))
    db.commit()
    return redirect(url_for('blog.index'))

@bp.route('/<int:id>/update', methods=('GET', 'POST'))
@login_required
def update(id):
    post = get_post(id)
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        body = request.form.get('body', '')
        tag_titles = list(dict.fromkeys(t.strip() for t in request.form.get('tags', '').split(',') if t.strip()))
        if not title:
            flash('Заголовок обязателен.', 'error')
        else:
            db = get_db()
            db.execute('UPDATE post SET title = ?, body = ? WHERE id = ?', (title, body, id))
            db.commit()
            return redirect(url_for('blog.index'))
    return render_template('blog/update.html', post=post)



