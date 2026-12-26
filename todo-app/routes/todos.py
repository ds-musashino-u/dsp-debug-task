from flask import Blueprint, abort, flash, render_template, request, redirect, url_for

from db import get_db
from routes.auth import login_required

bp = Blueprint("todos", __name__)


@bp.route("/")
@login_required
def index():
    keyword = request.args.get("keyword", "")
    status = request.args.get("status", "all")
    category_filter = request.args.get("category", "all")
    sql = """
        SELECT todos.*, categories.name AS category_name
        FROM todos
        LEFT JOIN categories ON categories.id = todos.category_id
        WHERE todos.title LIKE ?
    """
    params = [f"%{keyword}%"]

    if status == "done":
        sql += " AND todos.done = 1"
    elif status == "undone":
        sql += " AND todos.done = 0"

    if category_filter == "uncategorized":
        sql += " AND todos.category_id IS NULL"
    elif category_filter != "all":
        try:
            category_id = int(category_filter)
        except ValueError:
            abort(400, description="カテゴリの指定が正しくありません")
        sql += " AND todos.category_id = ?"
        params.append(category_id)

    sql += " ORDER BY todos.due_date"

    conn = get_db()
    try:
        todos = conn.execute(sql, params).fetchall()
        categories = conn.execute("SELECT * FROM categories ORDER BY name").fetchall()
    finally:
        conn.close()

    done_count = sum(1 for t in todos if t["done"])
    total_count = len(todos)
    progress = round(done_count / total_count * 100) if total_count else 0

    return render_template(
        "index.html",
        todos=todos,
        categories=categories,
        keyword=keyword,
        status=status,
        category_filter=category_filter,
        done_count=done_count,
        total_count=total_count,
        progress=progress,
    )


@bp.route("/add", methods=["POST"])
@login_required
def add():
    title = request.form["title"]
    due_date = request.form.get("due_date", "")
    category_id = _get_category_id(request.form.get("category_id", ""))
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO todos (title, due_date, category_id) VALUES (?, ?, ?)",
            (title, due_date, category_id),
        )
        conn.commit()
    finally:
        conn.close()
    return redirect(url_for("todos.index"))


@bp.route("/update/<int:todo_id>", methods=["POST"])
@login_required
def update(todo_id):
    title = request.form["title"]
    due_date = request.form.get("due_date", "")
    done = 1 if request.form.get("done") else 0
    category_id = _get_category_id(request.form.get("category_id", ""))
    conn = get_db()
    try:
        conn.execute(
            "UPDATE todos SET title = ?, done = ?, due_date = ?, category_id = ? WHERE id = ?",
            (title, done, due_date, category_id, todo_id),
        )
        conn.commit()
    finally:
        conn.close()
    return redirect(url_for("todos.index"))


@bp.route("/categories/add", methods=["POST"])
@login_required
def add_category():
    name = request.form.get("name", "").strip()
    if not _valid_category_name(name):
        return redirect(url_for("todos.index"))

    conn = get_db()
    try:
        if _category_name_exists(conn, name):
            flash("同じ名前のカテゴリがすでにあります")
            return redirect(url_for("todos.index"))
        conn.execute("INSERT INTO categories (name) VALUES (?)", (name,))
        conn.commit()
    finally:
        conn.close()
    return redirect(url_for("todos.index"))


@bp.route("/categories/update/<int:category_id>", methods=["POST"])
@login_required
def update_category(category_id):
    name = request.form.get("name", "").strip()
    if not _valid_category_name(name):
        return redirect(url_for("todos.index"))

    conn = get_db()
    try:
        category = conn.execute(
            "SELECT id FROM categories WHERE id = ?", (category_id,)
        ).fetchone()
        if category is None:
            abort(404)
        if _category_name_exists(conn, name, category_id):
            flash("同じ名前のカテゴリがすでにあります")
            return redirect(url_for("todos.index"))
        conn.execute(
            "UPDATE categories SET name = ? WHERE id = ?", (name, category_id)
        )
        conn.commit()
    finally:
        conn.close()
    return redirect(url_for("todos.index"))


def _get_category_id(value):
    if not value:
        return None
    try:
        category_id = int(value)
    except ValueError:
        abort(400, description="カテゴリの指定が正しくありません")

    conn = get_db()
    try:
        category = conn.execute(
            "SELECT id FROM categories WHERE id = ?", (category_id,)
        ).fetchone()
    finally:
        conn.close()
    if category is None:
        abort(400, description="選択したカテゴリが見つかりません")
    return category_id


def _valid_category_name(name):
    if not name:
        flash("カテゴリ名を入力してください")
        return False
    if len(name) > 50:
        flash("カテゴリ名は50文字以内で入力してください")
        return False
    return True


def _category_name_exists(conn, name, exclude_id=None):
    sql = "SELECT 1 FROM categories WHERE name = ? COLLATE NOCASE"
    params = [name]
    if exclude_id is not None:
        sql += " AND id != ?"
        params.append(exclude_id)
    return conn.execute(sql, params).fetchone() is not None


@bp.route("/delete", methods=["POST"])
@login_required
def delete():
    title = request.form["title"]
    conn = get_db()
    try:
        conn.execute("DELETE FROM todos WHERE title = ?", (title,))
        conn.commit()
    finally:
        conn.close()
    return redirect(url_for("todos.index"))
