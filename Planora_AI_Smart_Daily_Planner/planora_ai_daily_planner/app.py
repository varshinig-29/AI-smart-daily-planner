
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
# 3D FUTURISTIC GLASSMORPHISM THEME
# =========================================================

st.set_page_config(
    page_title="Planora | Smart Daily Planner",
    page_icon="💜",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_PATH = Path(__file__).with_name("planner.db")

PBKDF2_ITERATIONS = 300_000

LEGACY_SALT = b"planora-password-salt-v1"


# =========================================================
# DATABASE CONNECTION
# =========================================================

def get_db():

    conn = sqlite3.connect(DB_PATH, timeout=30)

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")

    return conn


# =========================================================
# DATABASE INITIALIZATION AND MIGRATION
# =========================================================

def init_db():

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

        # Check existing columns

        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(tasks)"
            ).fetchall()
        }

        # Add missing columns safely

        migrations = {
            "user_id": "INTEGER",
            "category": "TEXT NOT NULL DEFAULT 'Personal'",
            "priority": "TEXT NOT NULL DEFAULT 'Medium'",
            "due_time": "TEXT NOT NULL DEFAULT '17:00'",
            "completed": "INTEGER NOT NULL DEFAULT 0",
            "created_at": "TEXT NOT NULL DEFAULT ''"
        }

        for column, definition in migrations.items():

            if column not in columns:

                conn.execute(
                    f"ALTER TABLE tasks ADD COLUMN {column} {definition}"
                )

        # Assign old tasks to first registered user

        first_user = conn.execute("""
            SELECT id
            FROM users
            ORDER BY id
            LIMIT 1
        """).fetchone()

        if first_user:

            conn.execute("""
                UPDATE tasks
                SET user_id = ?
                WHERE user_id IS NULL
            """, (first_user["id"],))


# =========================================================
# PASSWORD SECURITY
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
                "sha256",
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

    # Support previous Planora password hashes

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
# USER LOGIN
# =========================================================

def login_user(email, password):

    with get_db() as conn:

        user = conn.execute("""
            SELECT id, name, email, password
            FROM users
            WHERE email = ?
        """, (
            email.strip().lower(),
        )).fetchone()

        if not user:

            return None

        if not verify_password(password, user["password"]):

            return None

        # Upgrade legacy password hashes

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


# =========================================================
# USER REGISTRATION
# =========================================================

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

        return True, "Account created successfully! Please log in."

    except sqlite3.IntegrityError:

        return False, "This email is already registered."


# =========================================================
# GET USER TASKS
# =========================================================

def get_tasks(user_id):

    with get_db() as conn:

        rows = conn.execute("""
            SELECT
                id,
                user_id,
                title,
                category,
                priority,
                due_date,
                due_time,
                completed,
                created_at
            FROM tasks
            WHERE user_id = ?
            ORDER BY
                completed ASC,
                due_date ASC,
                due_time ASC
        """, (
            user_id,
        )).fetchall()

    return [dict(row) for row in rows]


# =========================================================
# ADD TASK
# =========================================================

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
            INSERT INTO tasks (
                user_id,
                title,
                category,
                priority,
                due_date,
                due_time,
                completed,
                created_at
            )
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


# =========================================================
# UPDATE TASK STATUS
# =========================================================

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


# =========================================================
# DELETE TASK
# =========================================================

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
# SMART DAILY INSIGHTS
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
        )

    if len(pending_tasks) >= 5:

        suggestions.append(
            "You have several pending tasks. "
            "Try breaking larger tasks into smaller steps."
        )

    if not suggestions:

        suggestions.append(
            "Your schedule looks clear. "
            "Add a new goal or enjoy your free time!"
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
# INITIALIZE DATABASE
# =========================================================

init_db()


if "user" not in st.session_state:

    st.session_state.user = None


# =========================================================
# 3D FUTURISTIC GLASSMORPHISM THEME
# =========================================================

st.markdown("""
<style>

@import url(
'https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&display=swap'
);

/* MAIN BACKGROUND */

.stApp {

    background:
        radial-gradient(
            circle at 15% 15%,
            #39206B 0%,
            transparent 35%
        ),
        radial-gradient(
            circle at 85% 80%,
            #142F64 0%,
            transparent 35%
        ),
        linear-gradient(
            135deg,
            #080817,
            #11112B 55%,
            #090D20
        );

    font-family: 'Outfit', sans-serif;
}

.block-container {

    max-width: 1250px;

    padding-top: 2rem;

    padding-bottom: 3rem;
}

/* HEADINGS */

h1, h2, h3 {

    color: #FFFFFF !important;

    font-family: 'Outfit', sans-serif !important;

    font-weight: 700 !important;

    letter-spacing: 0.5px;
}

p, label, .stMarkdown {

    color: #D5D5F0;

    font-family: 'Outfit', sans-serif;
}

/* SIDEBAR */

[data-testid="stSidebar"] {

    background: linear-gradient(
        160deg,
        #17132E,
        #111A36,
        #17112C
    );

    border-right: 1px solid rgba(167, 139, 250, 0.25);
}

[data-testid="stSidebar"] * {

    color: #E9E7FF;
}

/* GLASS METRIC CARDS */

[data-testid="stMetric"] {

    background: linear-gradient(
        145deg,
        rgba(120, 90, 220, 0.23),
        rgba(30, 45, 95, 0.30)
    );

    backdrop-filter: blur(18px);

    border: 1px solid rgba(185, 160, 255, 0.28);

    border-radius: 22px;

    padding: 22px;

    box-shadow:
        0 12px 30px rgba(0, 0, 0, 0.35),
        inset 0 1px 1px rgba(255, 255, 255, 0.12);

    transition: all 0.3s ease;
}

[data-testid="stMetric"]:hover {

    transform: translateY(-7px) scale(1.02);

    box-shadow:
        0 18px 35px rgba(124, 58, 237, 0.28),
        inset 0 1px 1px rgba(255, 255, 255, 0.2);
}

[data-testid="stMetricLabel"] {

    color: #C4B5FD !important;

    font-size: 14px;
}

[data-testid="stMetricValue"] {

    color: #FFFFFF !important;

    font-weight: 800;

    text-shadow: 0 0 15px rgba(167, 139, 250, 0.5);
}

/* BUTTONS */

div.stButton > button,
div.stFormSubmitButton > button {

    background: linear-gradient(
        135deg,
        #8B5CF6,
        #6366F1,
        #3B82F6
    );

    color: #FFFFFF;

    border: 1px solid rgba(255, 255, 255, 0.2);

    border-radius: 13px;

    min-height: 43px;

    font-weight: 600;

    box-shadow:
        0 6px 0 #30206D,
        0 10px 20px rgba(99, 102, 241, 0.3);

    transition: all 0.2s ease;
}

div.stButton > button:hover,
div.stFormSubmitButton > button:hover {

    transform: translateY(-4px);

    box-shadow:
        0 9px 0 #30206D,
        0 15px 25px rgba(139, 92, 246, 0.4);

    color: #FFFFFF;
}

/* INPUT FIELDS */

.stTextInput input,
.stDateInput input,
.stTimeInput input,
.stSelectbox div[data-baseweb="select"] {

    background: rgba(30, 30, 65, 0.9) !important;

    color: #FFFFFF !important;

    border: 1px solid rgba(167, 139, 250, 0.4) !important;

    border-radius: 12px !important;
}

/* TASK CARDS */

[data-testid="stVerticalBlockBorderWrapper"] {

    background: linear-gradient(
        145deg,
        rgba(65, 55, 115, 0.38),
        rgba(20, 35, 75, 0.55)
    );

    backdrop-filter: blur(15px);

    border: 1px solid rgba(167, 139, 250, 0.3);

    border-radius: 20px;

    padding: 12px;

    box-shadow:
        0 12px 25px rgba(0, 0, 0, 0.25),
        inset 0 1px 1px rgba(255, 255, 255, 0.08);

    transition: all 0.3s ease;
}

[data-testid="stVerticalBlockBorderWrapper"]:hover {

    transform: translateY(-3px);

    border-color: #A78BFA;

    box-shadow:
        0 15px 30px rgba(124, 58, 237, 0.22);
}

/* PROGRESS BAR */

.stProgress > div > div > div {

    background: linear-gradient(
        90deg,
        #A855F7,
        #6366F1,
        #38BDF8
    );

    box-shadow: 0 0 12px rgba(139, 92, 246, 0.7);
}

.stProgress > div {

    background: rgba(255, 255, 255, 0.1);

    border-radius: 20px;
}

/* ALERTS */

[data-testid="stAlert"] {

    background: rgba(75, 60, 130, 0.3);

    border: 1px solid rgba(167, 139, 250, 0.3);

    border-radius: 14px;
}

/* FORMS */

[data-testid="stForm"] {

    background: rgba(35, 30, 75, 0.55);

    backdrop-filter: blur(15px);

    border: 1px solid rgba(167, 139, 250, 0.3);

    border-radius: 20px;

    padding: 22px;

    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.25);
}

/* DIVIDERS */

hr {

    border-color: rgba(167, 139, 250, 0.25);
}

/* LOGIN TITLE */

.auth-title {

    text-align: center;

    font-size: 3.2rem;

    font-weight: 800;

    letter-spacing: 5px;

    background: linear-gradient(
        90deg,
        #C4B5FD,
        #F0ABFC,
        #7DD3FC
    );

    -webkit-background-clip: text;

    -webkit-text-fill-color: transparent;

    filter: drop-shadow(
        0 0 15px rgba(168, 85, 247, 0.4)
    );
}

.auth-subtitle {

    text-align: center;

    color: #C4B5FD;

    margin-bottom: 2rem;

    font-size: 16px;
}

/* CHECKBOX */

.stCheckbox label {

    color: #E9E7FF !important;
}

/* CAPTIONS */

[data-testid="stCaptionContainer"] {

    color: #A5B4FC !important;
}

/* SELECTED TEXT */

::selection {

    background: #8B5CF6;

    color: white;
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# LOGIN AND REGISTRATION PAGE
# =========================================================

def authentication_page():

    st.markdown(
        '<div class="auth-title">✦ PLANORA ✦</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="auth-subtitle">'
        'Your personal space to plan, focus and achieve ✨'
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

        # LOGIN PAGE

        if mode == "Login":

            st.subheader("Welcome Back 💜")

            with st.form("login_form"):

                email = st.text_input(
                    "Email Address",
                    placeholder="Enter your email"
                )

                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password"
                )

                submitted = st.form_submit_button(
                    "LOGIN ✦",
                    use_container_width=True
                )

            if submitted:

                if not email.strip() or not password:

                    st.error(
                        "Please enter your email and password."
                    )

                else:

                    user = login_user(email, password)

                    if user:

                        st.session_state.user = user

                        st.success("Login successful!")

                        st.rerun()

                    else:

                        st.error(
                            "Invalid email address or password."
                        )

        # REGISTRATION PAGE

        else:

            st.subheader("Create Your Account ✨")

            with st.form("register_form"):

                name = st.text_input(
                    "Full Name",
                    placeholder="Enter your name"
                )

                email = st.text_input(
                    "Email Address",
                    placeholder="Enter your email"
                )

                password = st.text_input(
                    "Create Password",
                    type="password"
                )

                confirm_password = st.text_input(
                    "Confirm Password",
                    type="password"
                )

                submitted = st.form_submit_button(
                    "CREATE ACCOUNT ✦",
                    use_container_width=True
                )

            if submitted:

                clean_email = email.strip().lower()

                valid_email = re.fullmatch(
                    r"[^@\s]+@[^@\s]+\.[^@\s]+",
                    clean_email
                )

                if not name.strip() or not clean_email or not password:

                    st.error(
                        "Please complete all fields."
                    )

                elif not valid_email:

                    st.error(
                        "Enter a valid email address."
                    )

                elif len(password) < 8:

                    st.error(
                        "Password must contain at least 8 characters."
                    )

                elif password != confirm_password:

                    st.error(
                        "Passwords do not match."
                    )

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
            "✦ Organize your time. Focus on your goals. "
            "Make every day count."
        )


# =========================================================
# MAIN DASHBOARD
# =========================================================

def dashboard():

    user = st.session_state.user

    user_id = user["id"]

    # SIDEBAR

    with st.sidebar:

        st.markdown("## ✦ PLANORA")

        st.write(f"Welcome, **{user['name']}**!")

        st.caption(user["email"])

        st.divider()

        st.markdown("### Your Workspace")

        if st.button(
            "Logout",
            use_container_width=True
        ):

            st.session_state.user = None

            st.rerun()

        st.divider()

        st.caption("Plan • Focus • Achieve ✨")

    # MAIN TITLE

    st.title("✦ Your Daily Dashboard")

    st.write(
        f"Welcome, **{user['name']}**! "
        "Let's make today productive."
    )

    tasks = get_tasks(user_id)

    insights = get_insights(tasks)

    # PRODUCTIVITY OVERVIEW

    st.header("📊 Productivity Overview")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Tasks",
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
        "Completion Rate",
        f'{insights["completion_rate"]}%'
    )

    st.write("Your productivity progress")

    st.progress(
        insights["completion_rate"] / 100
    )

    c5, c6 = st.columns(2)

    c5.metric(
        "Due Today",
        insights["today"]
    )

    c6.metric(
        "Overdue Tasks",
        insights["overdue"]
    )

    st.divider()

    # ADD NEW TASK

    st.header("＋ Add a New Task")

    with st.form(
        "task_form",
        clear_on_submit=True
    ):

        title = st.text_input(
            "Task Title",
            placeholder="Example: Complete Python assignment"
        )

        col1, col2 = st.columns(2)

        with col1:

            category = st.selectbox(
                "Category",
                [
                    "Study",
                    "Work",
                    "Personal",
                    "Health"
                ]
            )

            priority = st.selectbox(
                "Priority",
                [
                    "High",
                    "Medium",
                    "Low"
                ]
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
            "＋ ADD TASK",
            use_container_width=True
        )

    if submitted:

        if not title.strip():

            st.error(
                "Please enter a task title."
            )

        else:

            add_task(
                user_id,
                title,
                category,
                priority,
                due_date,
                due_time
            )

            st.success(
                "Task added successfully!"
            )

            st.rerun()

    st.divider()

    # MANAGE TASKS

    st.header("📝 Manage Your Tasks")

    filter_option = st.selectbox(
        "Filter Tasks",
        [
            "All Tasks",
            "Pending Tasks",
            "Completed Tasks"
        ]
    )

    tasks = get_tasks(user_id)

    if filter_option == "Pending Tasks":

        tasks = [
            task for task in tasks
            if not task["completed"]
        ]

    elif filter_option == "Completed Tasks":

        tasks = [
            task for task in tasks
            if task["completed"]
        ]

    if not tasks:

        st.info(
            "No tasks found. Add a task to get started!"
        )

    for task in tasks:

        with st.container(border=True):

            col1, col2, col3 = st.columns([5, 1, 1])

            with col1:

                icon = (
                    "✅"
                    if task["completed"]
                    else "✦"
                )

                st.markdown(
                    f"### {icon} {task['title']}"
                )

                st.caption(
                    f"{task['category']} | "
                    f"{task['priority']} Priority | "
                    f"Due: {task['due_date']} "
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

    st.header("🤖 Smart Daily Suggestions")

    latest_tasks = get_tasks(user_id)

    latest_insights = get_insights(latest_tasks)

    for suggestion in latest_insights["suggestions"]:

        st.info(
            "💡 " + suggestion
        )

    if latest_insights["next_task"]:

        st.success(
            "Recommended Next Task: "
            + latest_insights["next_task"]["title"]
        )

    else:

        st.success(
            "All tasks completed! Keep achieving your goals!"
        )

    st.divider()

    st.markdown(
        "<center>✦ PLANORA | Designed for productivity ✦</center>",
        unsafe_allow_html=True
    )


# =========================================================
# APP ENTRY POINT
# =========================================================

if st.session_state.user is None:

    authentication_page()

else:

    dashboard()
