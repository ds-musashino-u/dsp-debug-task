from flask import Blueprint, abort, render_template, request, redirect, url_for

from db import get_db
from routes.auth import login_required

bp = Blueprint("todos", __name__)
CATEGORY_NAMES = ("学校", "仕事", "プライベート")


@bp.route("/")
@login_required
def index():
    keyword = request.args.get("keyword", "")
    status = request.args.get("status", "all")
    sql = f"""
        SELECT todos.*, categories.name AS category_name
        FROM todos
        LEFT JOIN categories
            ON categories.id = todos.category_id
            AND categories.name IN (?, ?, ?)
        WHERE todos.title LIKE '%{keyword}%'
    """
    params = list(CATEGORY_NAMES)

    if status == "done":
        sql += " AND todos.done = 1"
    elif status == "undone":
        sql += " AND todos.done = 0"

    sql += " ORDER BY todos.due_date"

    conn = get_db()
    try:
        todos = conn.execute(sql, params).fetchall()
        categories = conn.execute(
            "SELECT id, name FROM categories WHERE name IN (?, ?, ?) "
            "ORDER BY CASE name WHEN ? THEN 1 WHEN ? THEN 2 ELSE 3 END",
            (*CATEGORY_NAMES, *CATEGORY_NAMES[:2]),
        ).fetchall()
    finally:
        conn.close()

    done_count = sum(1 for t in todos if t["done"])
    total_count = len(todos)
    progress = round(done_count / total_count * 100)

    return render_template(
        "index.html",
        todos=todos,
        categories=categories,
        keyword=keyword,
        status=status,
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
            "SELECT id FROM categories WHERE id = ? AND name IN (?, ?, ?)",
            (category_id, *CATEGORY_NAMES),
        ).fetchone()
    finally:
        conn.close()
    if category is None:
        abort(400, description="選択したカテゴリは利用できません")
    return category_id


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
