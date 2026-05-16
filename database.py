"""
database.py — SQLite database setup and all CRUD operations for Arambh.
"""

import sqlite3
import os
from datetime import date, datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "arambh.db")


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create all tables if they don't exist."""
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT    NOT NULL,
            email       TEXT    UNIQUE NOT NULL,
            phone       TEXT,
            created_at  TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS goals (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id         INTEGER NOT NULL REFERENCES users(id),
            title           TEXT    NOT NULL,
            category        TEXT    NOT NULL,
            reminder_time   TEXT    NOT NULL,
            start_date      TEXT    DEFAULT (date('now')),
            is_active       INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            goal_id     INTEGER NOT NULL REFERENCES goals(id),
            log_date    TEXT    NOT NULL,
            completed   INTEGER NOT NULL DEFAULT 1,
            logged_at   TEXT    DEFAULT (datetime('now'))
        );

        CREATE UNIQUE INDEX IF NOT EXISTS ux_log_goal_date
            ON logs(goal_id, log_date);
    """)

    conn.commit()
    conn.close()
    print("✅ Database initialised at:", DB_PATH)


# ── Users ─────────────────────────────────────────────────────────────────────

def add_user(name: str, email: str, phone: str = "") -> int:
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO users (name, email, phone) VALUES (?, ?, ?)",
            (name, email, phone),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_user(user_id: int):
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    finally:
        conn.close()


def get_all_users():
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM users").fetchall()
    finally:
        conn.close()


# ── Goals ─────────────────────────────────────────────────────────────────────

def add_goal(user_id: int, title: str, category: str, reminder_time: str) -> int:
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO goals (user_id, title, category, reminder_time) VALUES (?, ?, ?, ?)",
            (user_id, title, category, reminder_time),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_goals_for_user(user_id: int):
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM goals WHERE user_id = ? AND is_active = 1", (user_id,)
        ).fetchall()
    finally:
        conn.close()


def get_all_active_goals():
    conn = get_connection()
    try:
        return conn.execute(
            """SELECT g.*, u.name AS user_name, u.email, u.phone
               FROM goals g JOIN users u ON g.user_id = u.id
               WHERE g.is_active = 1"""
        ).fetchall()
    finally:
        conn.close()


def deactivate_goal(goal_id: int):
    conn = get_connection()
    try:
        conn.execute("UPDATE goals SET is_active = 0 WHERE id = ?", (goal_id,))
        conn.commit()
    finally:
        conn.close()


# ── Logs ──────────────────────────────────────────────────────────────────────

def log_goal(goal_id: int, completed: bool = True, log_date: str = None) -> bool:
    log_date = log_date or str(date.today())
    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO logs (goal_id, log_date, completed)
               VALUES (?, ?, ?)
               ON CONFLICT(goal_id, log_date) DO UPDATE SET completed = excluded.completed""",
            (goal_id, log_date, int(completed)),
        )
        conn.commit()
        return True
    except Exception as e:
        print(f"Log error: {e}")
        return False
    finally:
        conn.close()


def get_streak(goal_id: int) -> int:
    """Count consecutive completed days ending today."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT log_date, completed FROM logs
               WHERE goal_id = ? AND completed = 1
               ORDER BY log_date DESC""",
            (goal_id,),
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        return 0

    streak = 0
    expected = date.today()
    for row in rows:
        d = date.fromisoformat(row["log_date"])
        if d == expected:
            streak += 1
            expected = date.fromordinal(expected.toordinal() - 1)
        else:
            break
    return streak


def get_logs_for_goal(goal_id: int):
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM logs WHERE goal_id = ? ORDER BY log_date DESC", (goal_id,)
        ).fetchall()
    finally:
        conn.close()


def get_completion_rate(goal_id: int, last_n_days: int = 30) -> float:
    conn = get_connection()
    try:
        row = conn.execute(
            """SELECT COUNT(*) AS completed_days FROM logs
               WHERE goal_id = ?
                 AND completed = 1
                 AND log_date >= date('now', ?)""",
            (goal_id, f"-{last_n_days} days"),
        ).fetchone()
    finally:
        conn.close()
    completed = row["completed_days"] if row else 0
    return round(completed / last_n_days, 4)


def export_training_data() -> list[dict]:
    """Return a list of dicts usable for ML training."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT g.id AS goal_id, g.category, g.user_id,
                      l.log_date, l.completed
               FROM goals g JOIN logs l ON g.id = l.goal_id
               ORDER BY g.id, l.log_date"""
        ).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


if __name__ == "__main__":
    init_db()
