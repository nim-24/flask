from flask import Blueprint, flash, g, redirect, render_template, request, url_for
import sqlite3
from werkzeug.exceptions import abort
from flaskr.auth import login_required
from flaskr.db import get_db

bp = Blueprint('blog', __name__)


def _post_tags(db, posts):
    for post in posts:
        post['tags'] = db.execute(
            'SELECT t.title FROM tags t JOIN post_tags pt ON t.id = pt.tag_id WHERE pt.post_id = ?',
            (post['id'],)
        ).fetchall()
        post['like_count'] = db.execute(
            'SELECT COUNT(*) FROM likes WHERE post_id = ?', (post['id'],)
        ).fetchone()[0]
        post['liked'] = bool(g.user and db.execute(
            'SELECT 1 FROM likes WHERE post_id = ? AND user_id = ?',
            (post['id'], g.user['id'])
        ).fetchone())
    return posts


@bp.route('/')
def index():
    db = get_db()
    query = request.args.get('q', '').strip()
    order = request.args.get('order', 'new')
    order_sql = 'p.created ASC' if order == 'old' else 'p.created DESC'
    sql = ('SELECT p.id, title, body, created, author_id, username'
           ' FROM post p JOIN user u ON p.author_id = u.id')
    params = []
    if query:
        sql += ' WHERE p.title LIKE ?'
        params.append(f'%{query}%')
    posts = db.execute(sql + f' ORDER BY {order_sql}', params).fetchall()
    _post_tags(db, posts)
    return render_template('blog/index.html', posts=posts, post_count=len(posts), query=query, order=order)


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
        'SELECT p.id, title, body, created, author_id, username'
        ' FROM post p JOIN user u ON p.author_id = u.id WHERE p.id = ?', (id,)
    ).fetchone()
    if post is None:
        abort(404)
    if check_author and post['author_id'] != g.user['id']:
        abort(403)
    return post


@bp.route('/<int:id>/like', methods=('POST',))
@login_required
def like(id):
    get_post(id, check_author=False)
    db = get_db()
    db.execute('INSERT OR IGNORE INTO likes (post_id, user_id) VALUES (?, ?)', (id, g.user['id']))
    db.commit()
    return redirect(request.referrer or url_for('blog.index'))


@bp.route('/<int:id>/delete', methods=('POST',))
@login_required
def delete(id):
    get_post(id)
    db = get_db()
    db.execute('DELETE FROM post_tags WHERE post_id = ?', (id,))
    db.execute('DELETE FROM likes WHERE post_id = ?', (id,))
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
        if not title:
            flash('Заголовок обязателен.', 'error')
        else:
            db = get_db()
            db.execute('UPDATE post SET title = ?, body = ? WHERE id = ?', (title, body, id))
            db.execute('DELETE FROM post_tags WHERE post_id = ?', (id,))
            tag_titles = list(dict.fromkeys(t.strip() for t in request.form.get('tags', '').split(',') if t.strip()))
            for tag_title in tag_titles:
                db.execute('INSERT OR IGNORE INTO tags (title) VALUES (?)', (tag_title,))
                tag_id = db.execute('SELECT id FROM tags WHERE title = ?', (tag_title,)).fetchone()['id']
                db.execute('INSERT INTO post_tags (post_id, tag_id) VALUES (?, ?)', (id, tag_id))
            db.commit()
            return redirect(url_for('blog.index'))
    return render_template('blog/update.html', post=post)


@bp.route('/user/<username>')
def user(username):
    db = get_db()
    author = db.execute('SELECT id, username FROM user WHERE username = ?', (username,)).fetchone()
    if author is None:
        abort(404)
    posts = db.execute(
        'SELECT p.id, title, body, created, author_id, username'
        ' FROM post p JOIN user u ON p.author_id = u.id WHERE author_id = ?'
        ' ORDER BY created DESC', (author['id'],)
    ).fetchall()
    _post_tags(db, posts)
    return render_template('blog/user.html', author=author, posts=posts)
