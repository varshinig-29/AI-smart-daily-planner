
import streamlit as st
import sqlite3
from datetime import datetime, date
from pathlib import Path

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Planora - AI Smart Daily Planner",
    page_icon="📅",
    layout="wide"
)

DB_PATH = Path(__file__).with_name("planner.db")


# ==========================================
# DATABASE CONNECTION
# ==========================================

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


# ==========================================
# DATABASE OPERATIONS
# ==========================================

def get_tasks():
    with get_db() as conn:
        rows = conn.execute("""
            SELECT * FROM tasks
            ORDER BY completed ASC, due_date ASC, due_time ASC
        """).fetchall()

    return [dict(row) for row in rows]


def add_task(title, category, priority, due_date, due_time):
    with get_db() as conn:
        conn.execute("""
            INSERT INTO tasks
            (title, category, priority, due_date, due_time, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            title,
            category,
            priority,
            due_date.isoformat(),
            due_time.strftime("%H:%M"),
            datetime.now().isoformat(timespec="seconds")
        ))


def update_task(task_id, completed):
    with get_db() as conn:
        conn.execute(
            "UPDATE tasks SET completed=? WHERE id=?",
            (int(completed), task_id)
        )


def delete_task(task_id):
    with get_db() as conn:
        conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))


# ==========================================
# SMART INSIGHTS
# ==========================================

def get_insights(tasks):
    today = date.today().isoformat()

    total = len(tasks)
    completed = sum(t["completed"] for t in tasks)
    pending = total - completed

    today_tasks = [
        t for t in tasks
        if t["due_date"] == today and not t["completed"]
    ]

    overdue = [
        t for t in tasks
        if t["due_date"] < today and not t["completed"]
    ]

    priority_order = {
        "High": 0,
        "Medium": 1,
        "Low": 2
    }

    pending_tasks = [t for t in tasks if not t["completed"]]

    pending_tasks.sort(
        key=lambda t: (
            priority_order.get(t["priority"], 1),
            t["due_date"],
            t["due_time"]
        )
    )

    suggestions = []

    if overdue:
        suggestions.append(
            f"You have {len(overdue)} overdue task(s). Review these first."
        )

    if today_tasks:
        suggestions.append(
            f"{len(today_tasks)} task(s) are due today. Start with the important ones."
        )

    high_tasks = [
        t for t in pending_tasks
        if t["priority"] == "High"
    ]

    if high_tasks:
        suggestions.append(
            f"Focus on your high-priority task: {high_tasks[0]['title']}"
        )

    if pending >= 5:
        suggestions.append(
            "Your task list is busy. Break large tasks into smaller steps."
        )

    if not suggestions:
        suggestions.append(
            "Your schedule looks clear. Add your next goal!"
        )

    completion_rate = round(
        completed / total * 100
    ) if total else 0

    return {
        "total": total,
        "completed": completed,
        "pending": pending,
        "today": len(today_tasks),
        "overdue": len(overdue),
        "completion_rate": completion_rate,
        "suggestions": suggestions,
        "next_task": pending_tasks[0] if pending_tasks else None
    }


# ==========================================
# INITIALIZE APPLICATION
# ==========================================

init_db()

st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg, #101827, #172554);
    color: white;
}
h1, h2, h3 {
    color: #ffffff !important;
}
.metric-card {
    background: #1e293b;
    padding: 20px;
    border-radius: 14px;
    border: 1px solid #334155;
}
div.stButton > button {
    border-radius: 9px;
}
</style>
""", unsafe_allow_html=True)


# ==========================================
# HEADER
# ==========================================

st.title("📅 Planora")
st.subheader("AI Smart Daily Planner")
st.write("Organize your day. Prioritize your goals. Stay productive.")

st.divider()

tasks = get_tasks()
insights = get_insights(tasks)


# ==========================================
# DASHBOARD
# ==========================================

st.header("📊 Dashboard")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Tasks", insights["total"])
c2.metric("Completed", insights["completed"])
c3.metric("Pending", insights["pending"])
c4.metric("Completion Rate", f'{insights["completion_rate"]}%')

st.progress(insights["completion_rate"] / 100)

c5, c6 = st.columns(2)
c5.metric("Due Today", insights["today"])
c6.metric("Overdue", insights["overdue"])

st.divider()


# ==========================================
# ADD NEW TASK
# ==========================================

st.header("➕ Add New Task")

with st.form("task_form", clear_on_submit=True):

    title = st.text_input(
        "Task Title",
        placeholder="Example: Complete Python assignment"
    )

    col1, col2 = st.columns(2)

    with col1:
        category = st.selectbox(
            "Category",
            ["Study", "Work", "Personal", "Health"]
        )

        priority = st.selectbox(
            "Priority",
            ["High", "Medium", "Low"]
        )

    with col2:
        due_date = st.date_input(
            "Due Date",
            value=date.today()
        )

        due_time = st.time_input(
            "Due Time"
        )

    submitted = st.form_submit_button(
        "Add Task",
        use_container_width=True
    )

    if submitted:
        if not title.strip():
            st.error("Please enter a task title.")
        else:
            add_task(
                title.strip(),
                category,
                priority,
                due_date,
                due_time
            )
            st.success("Task added successfully!")
            st.rerun()

st.divider()


# ==========================================
# TASK FILTERS
# ==========================================

st.header("📝 Manage Your Tasks")

filter_option = st.selectbox(
    "Filter Tasks",
    ["All Tasks", "Pending Tasks", "Completed Tasks"]
)

tasks = get_tasks()

if filter_option == "Pending Tasks":
    tasks = [t for t in tasks if not t["completed"]]

elif filter_option == "Completed Tasks":
    tasks = [t for t in tasks if t["completed"]]


# ==========================================
# DISPLAY TASKS
# ==========================================

if not tasks:
    st.info("No tasks found. Add a new task to get started!")

for task in tasks:

    with st.container(border=True):

        col1, col2, col3 = st.columns([5, 1, 1])

        with col1:
            status = "✅" if task["completed"] else "⏳"

            st.markdown(
                f"### {status} {task['title']}"
            )

            st.caption(
                f"Category: {task['category']} | "
                f"Priority: {task['priority']} | "
                f"Due: {task['due_date']} at {task['due_time']}"
            )

        with col2:
            new_status = st.checkbox(
                "Done",
                value=bool(task["completed"]),
                key=f"done_{task['id']}"
            )

            if new_status != bool(task["completed"]):
                update_task(task["id"], new_status)
                st.rerun()

        with col3:
            if st.button(
                "🗑️ Delete",
                key=f"delete_{task['id']}"
            ):
                delete_task(task["id"])
                st.rerun()


st.divider()


# ==========================================
# SMART SUGGESTIONS
# ==========================================

st.header("🤖 Smart Daily Suggestions")

tasks = get_tasks()
insights = get_insights(tasks)

for suggestion in insights["suggestions"]:
    st.info("💡 " + suggestion)

if insights["next_task"]:
    st.success(
        "Recommended Next Task: "
        + insights["next_task"]["title"]
    )
else:
    st.success("All tasks completed! Great work.")


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "Planora | AI Smart Daily Planner | "
    "Built using Python, Streamlit and SQLite"
)
