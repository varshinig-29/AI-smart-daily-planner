import streamlit as st
import sqlite3
import hashlib
import hmac
import secrets
import re
from datetime import datetime, date
from pathlib import Path

# =========================================================
# PLANORA - AI SMART DAILY PLANNER
# =========================================================

st.set_page_config(
    page_title="Planora | Smart Daily Planner",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_PATH = Path(__file__).with_name("planner.db")
PBKDF2_ITERATIONS = 300_000
LEGACY_SALT = b"planora-password-salt-v1"


# =========================================================
# DATABASE
# =========================================================

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create tables and migrate the original database."""

    with get_db() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                title TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'Personal',
                priority TEXT NOT NULL DEFAULT 'Medium',
                due_date TEXT NOT NULL,
                due_time TEXT NOT NULL DEFAULT '17:00',
                completed INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)

        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(tasks)"
            ).fetchall()
        }

        if "user_id" not in columns:
            conn.execute(
                "ALTER TABLE tasks ADD COLUMN user_id INTEGER"
            )

        if "category" not in columns:
            conn.execute("""
                ALTER TABLE tasks
                ADD COLUMN category TEXT NOT NULL DEFAULT 'Personal'
            """)

        if "priority" not in columns:
            conn.execute("""
                ALTER TABLE tasks
                ADD COLUMN priority TEXT NOT NULL DEFAULT 'Medium'
            """)

        if "due_time" not in columns:
            conn.execute("""
                ALTER TABLE tasks
                ADD COLUMN due_time TEXT NOT NULL DEFAULT '17:00'
            """)

        if "completed" not in columns:
            conn.execute("""
                ALTER TABLE tasks
                ADD COLUMN completed INTEGER NOT NULL DEFAULT 0
            """)

        if "created_at" not in columns:
            conn.execute("""
                ALTER TABLE tasks
                ADD COLUMN created_at TEXT NOT NULL DEFAULT ''
            """)

        first_user = conn.execute(
            "SELECT id FROM users ORDER BY id LIMIT 1"
        ).fetchone()

        if first_user:
            conn.execute(
                "UPDATE tasks SET user_id = ? WHERE user_id IS NULL",
                (first_user["id"],)
            )


# =========================================================
# PASSWORD HASHING
# =========================================================

def hash_password(password):

    salt = secrets.token_bytes(16)

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS
    )

    return (
        f"pbkdf2_sha256${PBKDF2_ITERATIONS}"
        f"${salt.hex()}${digest.hex()}"
    )


def verify_password(password, stored_hash):

    if stored_hash.startswith("pbkdf2_sha256$"):

        try:
            algorithm, iterations, salt_hex, digest_hex = (
                stored_hash.split("$")
            )

            calculated = hashlib.pbkdf2_hmac(
                algorithm.replace("pbkdf2_", ""),
                password.encode("utf-8"),
                bytes.fromhex(salt_hex),
                int(iterations)
            ).hex()

            return hmac.compare_digest(
                calculated,
                digest_hex
            )

        except (ValueError, TypeError):
            return False

    legacy_digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        LEGACY_SALT,
        200_000
    ).hex()

    return hmac.compare_digest(
        legacy_digest,
        stored_hash
    )


# =========================================================
# USER AUTHENTICATION
# =========================================================

def login_user(email, password):

    with get_db() as conn:

        user = conn.execute("""
            SELECT id, name, email, password
            FROM users
            WHERE email = ?
        """, (email.strip().lower(),)).fetchone()

        if not user:
            return None

        if not verify_password(password, user["password"]):
            return None

        if not user["password"].startswith("pbkdf2_sha256$"):

            conn.execute("""
                UPDATE users
                SET password = ?
                WHERE id = ?
            """, (
                hash_password(password),
                user["id"]
            ))

        return {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"]
        }


def register_user(name, email, password):

    try:

        with get_db() as conn:

            conn.execute("""
                INSERT INTO users
                (name, email, password, created_at)
                VALUES (?, ?, ?, ?)
            """, (
                name.strip(),
                email.strip().lower(),
                hash_password(password),
                datetime.now().isoformat(timespec="seconds")
            ))

        return True, "Account created successfully. Please log in."

    except sqlite3.IntegrityError:

        return False, "An account with this email already exists."


# =========================================================
# TASK MANAGEMENT
# =========================================================

def get_tasks(user_id):

    with get_db() as conn:

        rows = conn.execute("""
            SELECT id, user_id, title, category, priority,
                   due_date, due_time, completed, created_at
            FROM tasks
            WHERE user_id = ?
            ORDER BY completed ASC, due_date ASC, due_time ASC
        """, (user_id,)).fetchall()

    return [dict(row) for row in rows]


def add_task(
    user_id,
    title,
    category,
    priority,
    due_date,
    due_time
):

    with get_db() as conn:

        conn.execute("""
            INSERT INTO tasks
            (user_id, title, category, priority,
             due_date, due_time, completed, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 0, ?)
        """, (
            user_id,
            title.strip(),
            category,
            priority,
            due_date.isoformat(),
            due_time.strftime("%H:%M"),
            datetime.now().isoformat(timespec="seconds")
        ))


def update_task(task_id, user_id, completed):

    with get_db() as conn:

        conn.execute("""
            UPDATE tasks
            SET completed = ?
            WHERE id = ? AND user_id = ?
        """, (
            int(completed),
            task_id,
            user_id
        ))


def delete_task(task_id, user_id):

    with get_db() as conn:

        conn.execute("""
            DELETE FROM tasks
            WHERE id = ? AND user_id = ?
        """, (
            task_id,
            user_id
        ))


# =========================================================
# SMART SUGGESTIONS
# =========================================================

def get_insights(tasks):

    today = date.today().isoformat()

    total = len(tasks)

    completed = sum(
        int(task["completed"])
        for task in tasks
    )

    pending_tasks = [
        task for task in tasks
        if not task["completed"]
    ]

    today_tasks = [
        task for task in pending_tasks
        if task["due_date"] == today
    ]

    overdue_tasks = [
        task for task in pending_tasks
        if task["due_date"] < today
    ]

    priority_order = {
        "High": 0,
        "Medium": 1,
        "Low": 2
    }

    pending_tasks.sort(
        key=lambda task: (
            priority_order.get(task["priority"], 1),
            task["due_date"],
            task["due_time"]
        )
    )

    suggestions = []

    if overdue_tasks:
        suggestions.append(
            f"You have {len(overdue_tasks)} overdue task(s). "
            "Review their deadlines."
        )

    if today_tasks:
        suggestions.append(
            f"{len(today_tasks)} pending task(s) are due today."
        )

    high_priority = [
        task for task in pending_tasks
        if task["priority"] == "High"
    ]

    if high_priority:
        suggestions.append(
            "Start with your high-priority task: "
            + high_priority[0]["title"]
            + "."
        )

    if len(pending_tasks) >= 5:
        suggestions.append(
            "Your task list is busy. Break larger tasks into smaller steps."
        )

    if not suggestions:
        suggestions.append(
            "Your schedule looks clear. Add a goal or enjoy your free time."
        )

    return {
        "total": total,
        "completed": completed,
        "pending": total - completed,
        "today": len(today_tasks),
        "overdue": len(overdue_tasks),
        "completion_rate": (
            round(completed / total * 100)
            if total else 0
        ),
        "suggestions": suggestions,
        "next_task": (
            pending_tasks[0]
            if pending_tasks else None
        )
    }


# =========================================================
# INITIALIZE DATABASE AND SESSION
# =========================================================

init_db()

if "user" not in st.session_state:
    st.session_state.user = None


# =========================================================
# DESIGN
# =========================================================

st.markdown("""
<style>

.stApp {
    background: linear-gradient(
        135deg,
        #0b1220 0%,
        #14213d 55%,
        #172554 100%
    );
}

.block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
}

h1, h2, h3 {
    color: #f8fafc !important;
}

p, label, .stMarkdown {
    color: #e2e8f0;
}

[data-testid="stMetric"] {
    background: rgba(30, 41, 59, 0.92);
    border: 1px solid #334155;
    padding: 16px;
    border-radius: 14px;
}

div.stButton > button,
div.stFormSubmitButton > button {
    border-radius: 10px;
    font-weight: 600;
    min-height: 42px;
}

.auth-title {
    text-align: center;
    font-size: 2.5rem;
    font-weight: 800;
    color: #ffffff;
    letter-spacing: 2px;
}

.auth-subtitle {
    text-align: center;
    color: #cbd5e1;
    margin-bottom: 1.5rem;
}

.small-muted {
    color: #94a3b8;
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# LOGIN AND REGISTRATION PAGE
# =========================================================

def authentication_page():

    st.markdown(
        '<div class="auth-title">📅 PLANORA</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="auth-subtitle">'
        'Your personal smart daily planner'
        '</div>',
        unsafe_allow_html=True
    )

    _, center, _ = st.columns([1, 1.25, 1])

    with center:

        mode = st.radio(
            "Account",
            ["Login", "Register"],
            horizontal=True,
            label_visibility="collapsed"
        )

        # LOGIN
        if mode == "Login":

            st.subheader("Welcome back")

            with st.form("login_form"):

                email = st.text_input("Email address")

                password = st.text_input(
                    "Password",
                    type="password"
                )

                submitted = st.form_submit_button(
                    "Login",
                    use_container_width=True
                )

            if submitted:

                if not email.strip() or not password:

                    st.error(
                        "Enter your email address and password."
                    )

                else:

                    user = login_user(email, password)

                    if user:

                        st.session_state.user = user

                        st.success("Login successful.")

                        st.rerun()

                    else:

                        st.error(
                            "Invalid email address or password."
                        )

        # REGISTER
        else:

            st.subheader("Create your account")

            with st.form("register_form"):

                name = st.text_input("Full name")

                email = st.text_input("Email address")

                password = st.text_input(
                    "Create password",
                    type="password"
                )

                confirm_password = st.text_input(
                    "Confirm password",
                    type="password"
                )

                submitted = st.form_submit_button(
                    "Create account",
                    use_container_width=True
                )

            if submitted:

                clean_email = email.strip().lower()

                valid_email = re.fullmatch(
                    r"[^@\s]+@[^@\s]+\.[^@\s]+",
                    clean_email
                )

                if not name.strip() or not clean_email or not password:

                    st.error("Please complete all fields.")

                elif not valid_email:

                    st.error("Enter a valid email address.")

                elif len(password) < 8:

                    st.error(
                        "Password must contain at least 8 characters."
                    )

                elif password != confirm_password:

                    st.error("Passwords do not match.")

                else:

                    success, message = register_user(
                        name,
                        clean_email,
                        password
                    )

                    if success:

                        st.success(message)

                    else:

                        st.error(message)

        st.caption(
            "Your tasks are associated with your account. "
            "Use a unique password and do not share it."
        )


# =========================================================
# MAIN DASHBOARD
# =========================================================

def dashboard():

    user = st.session_state.user

    user_id = user["id"]

    # SIDEBAR
    with st.sidebar:

        st.markdown("## 📅 Planora")

        st.write(f"Signed in as **{user['name']}**")

        st.caption(user["email"])

        st.divider()

        if st.button("Logout", use_container_width=True):

            st.session_state.user = None

            st.rerun()

        st.markdown("---")

        st.caption("Plan your day. Focus on what matters.")

    # MAIN TITLE
    st.title("📅 Planora")

    st.write(
        f"Welcome, **{user['name']}**! "
        "Here's your productivity overview."
    )

    tasks = get_tasks(user_id)

    insights = get_insights(tasks)

    # DASHBOARD METRICS
    st.header("📊 Your Dashboard")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total tasks",
        insights["total"]
    )

    c2.metric(
        "Completed",
        insights["completed"]
    )

    c3.metric(
        "Pending",
        insights["pending"]
    )

    c4.metric(
        "Completion rate",
        f'{insights["completion_rate"]}%'
    )

    st.progress(
        insights["completion_rate"] / 100
    )

    c5, c6 = st.columns(2)

    c5.metric(
        "Due today",
        insights["today"]
    )

    c6.metric(
        "Overdue",
        insights["overdue"]
    )

    st.divider()

    # ADD TASK
    st.header("➕ Add a new task")

    with st.form(
        "task_form",
        clear_on_submit=True
    ):

        title = st.text_input(
            "Task title",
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
                "Due date",
                value=date.today()
            )

            due_time = st.time_input("Due time")

        submitted = st.form_submit_button(
            "Add task",
            use_container_width=True
        )

    if submitted:

        if not title.strip():

            st.error("Please enter a task title.")

        else:

            add_task(
                user_id,
                title,
                category,
                priority,
                due_date,
                due_time
            )

            st.success("Task added successfully.")

            st.rerun()

    st.divider()

    # MANAGE TASKS
    st.header("📝 Manage your tasks")

    filter_option = st.selectbox(
        "Show tasks",
        [
            "All tasks",
            "Pending tasks",
            "Completed tasks"
        ]
    )

    tasks = get_tasks(user_id)

    if filter_option == "Pending tasks":

        tasks = [
            task for task in tasks
            if not task["completed"]
        ]

    elif filter_option == "Completed tasks":

        tasks = [
            task for task in tasks
            if task["completed"]
        ]

    if not tasks:

        st.info(
            "No tasks in this view. Add a task to get started."
        )

    for task in tasks:

        with st.container(border=True):

            col1, col2, col3 = st.columns([5, 1, 1])

            with col1:

                icon = (
                    "✅"
                    if task["completed"]
                    else "⏳"
                )

                st.markdown(
                    f"### {icon} {task['title']}"
                )

                st.caption(
                    f"{task['category']} • "
                    f"{task['priority']} priority • "
                    f"Due {task['due_date']} "
                    f"at {task['due_time']}"
                )

            with col2:

                checked = st.checkbox(
                    "Done",
                    value=bool(task["completed"]),
                    key=f"done_{user_id}_{task['id']}"
                )

                if checked != bool(task["completed"]):

                    update_task(
                        task["id"],
                        user_id,
                        checked
                    )

                    st.rerun()

            with col3:

                if st.button(
                    "🗑️ Delete",
                    key=f"delete_{user_id}_{task['id']}"
                ):

                    delete_task(
                        task["id"],
                        user_id
                    )

                    st.rerun()

    st.divider()

    # SMART SUGGESTIONS
    st.header("🤖 Smart daily suggestions")

    latest_tasks = get_tasks(user_id)

    latest_insights = get_insights(latest_tasks)

    for suggestion in latest_insights["suggestions"]:

        st.info("💡 " + suggestion)

    if latest_insights["next_task"]:

        st.success(
            "Recommended next task: "
            + latest_insights["next_task"]["title"]
        )

    else:

        st.success(
            "All tasks completed. Great work!"
        )

    st.divider()

    st.caption(
        "Planora | Built with Python, Streamlit and SQLite. "
        "Smart suggestions are rule-based."
    )


# =========================================================
# APP ENTRY POINT
# =========================================================

if st.session_state.user is None:

    authentication_page()

else:

    dashboard()
