
import streamlit as st
import sqlite3
import hashlib
import hmac
from datetime import datetime, date
from pathlib import Path

# ==========================================
# PAGE CONFIG
# ==========================================

st.set_page_config(
    page_title="Planora - Smart Daily Planner",
    page_icon="📅",
    layout="wide"
)

DB_PATH = Path(__file__).with_name("planner.db")


# ==========================================
# DATABASE
# ==========================================

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'Personal',
                priority TEXT NOT NULL DEFAULT 'Medium',
                due_date TEXT NOT NULL,
                due_time TEXT NOT NULL DEFAULT '17:00',
                completed INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)


# ==========================================
# PASSWORD SECURITY
# ==========================================

def hash_password(password):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        b"planora-password-salt-v1",
        200000
    ).hex()


def verify_password(password, stored_hash):
    return hmac.compare_digest(
        hash_password(password),
        stored_hash
    )


# ==========================================
# REGISTER USER
# ==========================================

def register_user(name, email, password):

    try:
        with get_db() as conn:
            conn.execute("""
                INSERT INTO users
                (name, email, password, created_at)
                VALUES (?, ?, ?, ?)
            """, (
                name,
                email.lower(),
                hash_password(password),
                datetime.now().isoformat(timespec="seconds")
            ))

        return True

    except sqlite3.IntegrityError:
        return False


# ==========================================
# LOGIN USER
# ==========================================

def login_user(email, password):

    with get_db() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE email=?",
            (email.lower(),)
        ).fetchone()

    if user and verify_password(password, user["password"]):
        return dict(user)

    return None


# ==========================================
# TASK OPERATIONS
# ==========================================

def get_tasks(user_id):

    with get_db() as conn:
        rows = conn.execute("""
            SELECT * FROM tasks
            WHERE user_id=?
            ORDER BY completed ASC, due_date ASC, due_time ASC
        """, (user_id,)).fetchall()

    return [dict(row) for row in rows]


def add_task(user_id, title, category, priority, due_date, due_time):

    with get_db() as conn:
        conn.execute("""
            INSERT INTO tasks
            (user_id, title, category, priority,
             due_date, due_time, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            title,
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
            SET completed=?
            WHERE id=? AND user_id=?
        """, (int(completed), task_id, user_id))


def delete_task(task_id, user_id):

    with get_db() as conn:
        conn.execute("""
            DELETE FROM tasks
            WHERE id=? AND user_id=?
        """, (task_id, user_id))


# ==========================================
# INSIGHTS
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

    pending_tasks = [
        t for t in tasks if not t["completed"]
    ]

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
            f"You have {len(overdue)} overdue task(s). Review them first."
        )

    if today_tasks:
        suggestions.append(
            f"{len(today_tasks)} task(s) are due today."
        )

    high_tasks = [
        t for t in pending_tasks
        if t["priority"] == "High"
    ]

    if high_tasks:
        suggestions.append(
            f"Focus on: {high_tasks[0]['title']}"
        )

    if pending >= 5:
        suggestions.append(
            "Break large tasks into smaller steps."
        )

    if not suggestions:
        suggestions.append(
            "Your schedule looks clear. Add your next goal!"
        )

    return {
        "total": total,
        "completed": completed,
        "pending": pending,
        "today": len(today_tasks),
        "overdue": len(overdue),
        "completion_rate": round(
            completed / total * 100
        ) if total else 0,
        "suggestions": suggestions,
        "next_task": pending_tasks[0] if pending_tasks else None
    }


# ==========================================
# INITIALIZE
# ==========================================

init_db()

if "user" not in st.session_state:
    st.session_state.user = None

if "auth_page" not in st.session_state:
    st.session_state.auth_page = "Login"


# ==========================================
# CUSTOM DESIGN
# ==========================================

st.markdown("""
<style>

.stApp {
    background: linear-gradient(135deg, #0f172a, #172554);
    color: white;
}

h1, h2, h3 {
    color: #ffffff !important;
}

p, label {
    color: #e2e8f0;
}

div.stButton > button {
    border-radius: 10px;
    font-weight: 600;
}

[data-testid="stMetric"] {
    background: #1e293b;
    padding: 18px;
    border-radius: 12px;
    border: 1px solid #334155;
}

.auth-box {
    background: #1e293b;
    padding: 25px;
    border-radius: 16px;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# LOGIN / REGISTER PAGE
# ==========================================

def authentication_page():

    st.markdown(
        "<h1 style='text-align:center;'>📅 PLANORA</h1>",
        unsafe_allow_html=True
    )

    st.markdown(
        "<p style='text-align:center;'>"
        "Your Personal Smart Daily Planner"
        "</p>",
        unsafe_allow_html=True
    )

    st.write("")

    left, center, right = st.columns([1, 1.3, 1])

    with center:

        st.markdown(
            "<div class='auth-box'>",
            unsafe_allow_html=True
        )

        page = st.radio(
            "Choose an option",
            ["Login", "Register"],
            horizontal=True,
            label_visibility="collapsed"
        )

        if page == "Login":

            st.subheader("Welcome Back!")

            email = st.text_input(
                "Email Address",
                key="login_email"
            )

            password = st.text_input(
                "Password",
                type="password",
                key="login_password"
            )

            if st.button("Login", use_container_width=True):

                if not email.strip() or not password:
                    st.error("Please enter your email and password.")

                else:
                    user = login_user(email.strip(), password)

                    if user:
                        st.session_state.user = user
                        st.success("Login successful!")
                        st.rerun()

                    else:
                        st.error("Invalid email or password.")

        else:

            st.subheader("Create Your Account")

            name = st.text_input(
                "Full Name",
                key="register_name"
            )

            email = st.text_input(
                "Email Address",
                key="register_email"
            )

            password = st.text_input(
                "Create Password",
                type="password",
                key="register_password"
            )

            confirm = st.text_input(
                "Confirm Password",
                type="password",
                key="register_confirm"
            )

            if st.button("Create Account", use_container_width=True):

                if not name.strip() or not email.strip() or not password:
                    st.error("Please fill in all fields.")

                elif "@" not in email or "." not in email.split("@")[-1]:
                    st.error("Please enter a valid email address.")

                elif len(password) < 8:
                    st.error("Password must contain at least 8 characters.")

                elif password != confirm:
                    st.error("Passwords do not match.")

                else:
                    success = register_user(
                        name.strip(),
                        email.strip(),
                        password
                    )

                    if success:
                        st.success("Account created! Please log in.")
                    else:
                        st.error("This email is already registered.")

        st.markdown("</div>", unsafe_allow_html=True)


# ==========================================
# MAIN DASHBOARD
# ==========================================

def dashboard():

    user = st.session_state.user
    user_id = user["id"]

    col1, col2 = st.columns([4, 1])

    with col1:
        st.title("📅 Planora")
        st.write(f"Welcome, **{user['name']}**!")

    with col2:
        st.write("")
        if st.button("Logout", use_container_width=True):
            st.session_state.user = None
            st.rerun()

    st.divider()

    tasks = get_tasks(user_id)
    insights = get_insights(tasks)

    # DASHBOARD

    st.header("📊 Your Dashboard")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Tasks", insights["total"])
    c2.metric("Completed", insights["completed"])
    c3.metric("Pending", insights["pending"])
    c4.metric("Completion", f'{insights["completion_rate"]}%')

    st.progress(insights["completion_rate"] / 100)

    c5, c6 = st.columns(2)

    c5.metric("Due Today", insights["today"])
    c6.metric("Overdue", insights["overdue"])

    st.divider()

    # ADD TASK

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

            due_time = st.time_input("Due Time")

        submitted = st.form_submit_button(
            "Add Task",
            use_container_width=True
        )

        if submitted:

            if not title.strip():
                st.error("Please enter a task title.")

            else:
                add_task(
                    user_id,
                    title.strip(),
                    category,
                    priority,
                    due_date,
                    due_time
                )

                st.success("Task added successfully!")
                st.rerun()

    st.divider()

    # TASK MANAGEMENT

    st.header("📝 Manage Your Tasks")

    filter_option = st.selectbox(
        "Filter Tasks",
        ["All Tasks", "Pending Tasks", "Completed Tasks"]
    )

    tasks = get_tasks(user_id)

    if filter_option == "Pending Tasks":
        tasks = [t for t in tasks if not t["completed"]]

    elif filter_option == "Completed Tasks":
        tasks = [t for t in tasks if t["completed"]]

    if not tasks:
        st.info("No tasks found. Add a task to get started!")

    for task in tasks:

        with st.container(border=True):

            c1, c2, c3 = st.columns([5, 1, 1])

            with c1:

                status = "✅" if task["completed"] else "⏳"

                st.markdown(
                    f"### {status} {task['title']}"
                )

                st.caption(
                    f"{task['category']} | "
                    f"{task['priority']} Priority | "
                    f"{task['due_date']} at {task['due_time']}"
                )

            with c2:

                checked = st.checkbox(
                    "Done",
                    value=bool(task["completed"]),
                    key=f"done_{task['id']}"
                )

                if checked != bool(task["completed"]):
                    update_task(
                        task["id"],
                        user_id,
                        checked
                    )
                    st.rerun()

            with c3:

                if st.button(
                    "🗑️ Delete",
                    key=f"delete_{task['id']}"
                ):
                    delete_task(task["id"], user_id)
                    st.rerun()

    st.divider()

    # SMART SUGGESTIONS

    st.header("🤖 Smart Daily Suggestions")

    tasks = get_tasks(user_id)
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

    st.divider()

    st.caption(
        "Planora | Smart Daily Planner | "
        "Python + Streamlit + SQLite"
    )


# ==========================================
# APPLICATION ROUTING
# ==========================================

if st.session_state.user is None:
    authentication_page()

else:
    dashboard()
