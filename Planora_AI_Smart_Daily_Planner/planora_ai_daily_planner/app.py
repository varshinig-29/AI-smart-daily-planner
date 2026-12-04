from flask import Flask, render_template, request, jsonify
import sqlite3
from datetime import datetime, date
from pathlib import Path

app = Flask(__name__)
DB_PATH = Path(__file__).with_name("planner.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'Personal',
                priority TEXT NOT NULL DEFAULT 'Medium',
                due_date TEXT NOT NULL,
                due_time TEXT NOT NULL DEFAULT '17:00',
                completed INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)

@app.route("/")
def home():
    return render_template("index.html")

@app.get("/api/tasks")
def get_tasks():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM tasks ORDER BY completed ASC, due_date ASC, due_time ASC").fetchall()
    return jsonify([dict(row) for row in rows])

@app.post("/api/tasks")
def add_task():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    due_date = (data.get("due_date") or "").strip()
    due_time = (data.get("due_time") or "17:00").strip()
    category = (data.get("category") or "Personal").strip()
    priority = (data.get("priority") or "Medium").strip()
    if not title or not due_date:
        return jsonify({"error": "Please enter a task title and due date."}), 400
    if priority not in ("High", "Medium", "Low"):
        priority = "Medium"
    if category not in ("Study", "Work", "Personal", "Health"):
        category = "Personal"
    try:
        datetime.strptime(due_date, "%Y-%m-%d")
        datetime.strptime(due_time, "%H:%M")
    except ValueError:
        return jsonify({"error": "Please enter a valid date and time."}), 400
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO tasks(title, category, priority, due_date, due_time, created_at) VALUES(?,?,?,?,?,?)",
            (title, category, priority, due_date, due_time, datetime.now().isoformat(timespec="seconds"))
        )
        task_id = cur.lastrowid
        row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    return jsonify(dict(row)), 201

@app.patch("/api/tasks/<int:task_id>")
def update_task(task_id):
    data = request.get_json(silent=True) or {}
    with get_db() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            return jsonify({"error": "Task not found."}), 404
        completed = int(bool(data.get("completed", not row["completed"])))
        conn.execute("UPDATE tasks SET completed=? WHERE id=?", (completed, task_id))
        updated = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    return jsonify(dict(updated))

@app.delete("/api/tasks/<int:task_id>")
def delete_task(task_id):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        if cur.rowcount == 0:
            return jsonify({"error": "Task not found."}), 404
    return jsonify({"success": True})

@app.get("/api/insights")
def insights():
    today = date.today().isoformat()
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM tasks").fetchall()
    tasks = [dict(r) for r in rows]
    total = len(tasks)
    done = sum(t["completed"] for t in tasks)
    today_tasks = [t for t in tasks if t["due_date"] == today and not t["completed"]]
    overdue = [t for t in tasks if t["due_date"] < today and not t["completed"]]
    pending = [t for t in tasks if not t["completed"]]
    priority_order = {"High": 0, "Medium": 1, "Low": 2}
    pending.sort(key=lambda t: (priority_order.get(t["priority"], 1), t["due_date"], t["due_time"]))
    suggestions = []
    if overdue:
        suggestions.append(f"You have {len(overdue)} overdue task(s). Review these first and move any unrealistic deadline.")
    if today_tasks:
        suggestions.append(f"There are {len(today_tasks)} task(s) due today. Start with the highest-priority item.")
    high = [t for t in pending if t["priority"] == "High"]
    if high:
        suggestions.append(f"Focus block: reserve your first uninterrupted work session for “{high[0]['title']}”.")
    if len(pending) >= 5:
        suggestions.append("Your task list is busy. Break large tasks into smaller 25–40 minute steps.")
    if not suggestions:
        suggestions.append("Your schedule looks clear. Add your next goal or enjoy some focused free time.")
    return jsonify({
        "total": total, "completed": done, "pending": total-done,
        "today": len(today_tasks), "overdue": len(overdue),
        "completion_rate": round((done/total)*100) if total else 0,
        "suggestions": suggestions,
        "next_task": pending[0] if pending else None
    })

init_db()

if __name__ == "__main__":
    app.run(debug=True)
