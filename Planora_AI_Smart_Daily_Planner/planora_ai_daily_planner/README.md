# Planora — AI Smart Daily Planner

A responsive full-stack daily planner built with HTML, CSS, JavaScript, Python Flask and SQLite.

## Features
- Add tasks with category, priority, due date and time
- Mark tasks as completed or reopen them
- Delete tasks
- Filter All / Pending / Done
- Dashboard statistics and completion rate
- Smart task suggestions based on priorities and due dates
- Automatically highlights overdue and today's tasks
- Responsive layout for desktop and mobile

> The current "AI" briefing uses transparent rule-based scheduling suggestions. It is a working prototype foundation; connect an AI API later for natural-language planning and personalized recommendations.

## Run in VS Code

1. Install Python 3.10 or newer.
2. Open this folder in VS Code.
3. Open Terminal → New Terminal.
4. Create a virtual environment (optional but recommended):

   **Windows**
   ```bash
   python -m venv venv
   venv\\Scripts\\activate
   ```

5. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

6. Run the website:
   ```bash
   python app.py
   ```

7. Open this address in your browser:
   `http://127.0.0.1:5000`

The `planner.db` database is created automatically when the app starts.

## Main project structure

```text
planora_ai_daily_planner/
│ app.py
│ requirements.txt
│ README.md
├── templates/
│   └── index.html
└── static/
    ├── style.css
    └── app.js
```

## Capstone extensions
- Add user login and individual task ownership
- Replace SQLite with Supabase PostgreSQL
- Add an AI API for natural-language daily plans
- Add calendar view, reminders and weekly analytics
- Deploy the Flask app on Render or another Python hosting service
