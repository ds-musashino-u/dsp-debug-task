from flask import Blueprint, render_template, request, redirect, url_for

from db import get_db
from routes.auth import login_required

bp = Blueprint("todos", __name__)


@bp.route("/")
@login_required
def index():
    keyword = request.args.get("keyword", "")
    status = request.args.get("status", "all")

    sql = f"SELECT * FROM todos WHERE title LIKE '%{keyword}%'"

    if status == "done":
        sql += " AND id IN (SELECT id FROM todos WHERE done = 1)"
    elif status == "undone":
        sql += " AND id IN (SELECT id FROM todos WHERE done = 0)"

    sql += " ORDER BY due_date"

    message = None
    conn = get_db()
    try:
        todos = conn.execute(sql).fetchall()
        if not todos and keyword and status in ("done", "undone"):
            other_done = 0 if status == "done" else 1
            other_todo = conn.execute(
                "SELECT 1 FROM todos WHERE title LIKE ? AND done = ? LIMIT 1",
                (f"%{keyword}%", other_done),
            ).fetchone()
            if other_todo:
                if status == "done":
                    message = "そのタスクはまだ完了していません"
                else:
                    message = "そのタスクはすでに完了しています"
    finally:
        conn.close()

    done_count = sum(1 for t in todos if t["done"])
    total_count = len(todos)
    progress = 0 if message else round(done_count / total_count * 100)

    return render_template(
        "index.html",
        todos=todos,
        keyword=keyword,
        status=status,
        done_count=done_count,
        total_count=total_count,
        progress=progress,
        message=message,
    )


@bp.route("/add", methods=["POST"])
@login_required
def add():
    title = request.form["title"]
    due_date = request.form.get("due_date", "")
    conn = get_db()
    try:
        conn.execute("INSERT INTO todos (title, due_date) VALUES (?, ?)", (title, due_date))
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
    conn = get_db()
    try:
        conn.execute(
            "UPDATE todos SET title = ?, done = ?, due_date = ? WHERE id = ?",
            (title, done, due_date, todo_id),
        )
        conn.commit()
    finally:
        conn.close()
    return redirect(url_for("todos.index"))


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
