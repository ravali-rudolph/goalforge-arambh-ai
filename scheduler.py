"""
scheduler.py — Daily reminder engine using APScheduler.
Runs as a background process that fires goal reminders at the right time.
"""

import time
import logging
from datetime import date
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("arambh.scheduler")


def _build_reminder_payload(goal: dict) -> dict:
    """
    Given a goal row (from DB), compute risk and build the full message.
    Returns a dict with all fields needed by notifier.send_reminder().
    """
    from database import get_streak, get_completion_rate, get_logs_for_goal
    from models.consistency_model import predict_skip_risk
    from models.motivator import generate_message, get_subject_line

    goal_id  = goal["id"]
    category = goal["category"]
    user_name = goal.get("user_name", "")

    streak          = get_streak(goal_id)
    completion_rate = get_completion_rate(goal_id, last_n_days=30)

    # Count skips in last 7 days
    logs = get_logs_for_goal(goal_id)
    recent_logs = [l for l in logs
                   if l["log_date"] >= str(date.fromordinal(date.today().toordinal() - 7))]
    skip_last_7 = sum(1 for l in recent_logs if not l["completed"])

    from database import get_connection
    conn = get_connection()
    row = conn.execute(
        "SELECT julianday('now') - julianday(start_date) AS days FROM goals WHERE id = ?",
        (goal_id,)
    ).fetchone()
    conn.close()
    days_since_start = int(row["days"]) if row and row["days"] else 1

    record = {
        "streak":           streak,
        "completion_rate":  completion_rate,
        "days_since_start": days_since_start,
        "category":         category,
        "total_logs":       len(logs),
        "skip_last_7":      skip_last_7,
    }

    risk = predict_skip_risk(record)
    risk_level = risk["risk_level"]

    message = generate_message(
        category=category,
        streak=streak,
        risk_level=risk_level,
        user_name=user_name,
    )
    subject = get_subject_line(category, streak, risk_level)

    return {
        "user_name": user_name,
        "email":     goal.get("email", ""),
        "phone":     goal.get("phone", ""),
        "subject":   subject,
        "message":   message,
        "risk_level": risk_level,
    }


def fire_reminders():
    """
    Called by the scheduler every minute.
    Checks which goals have a reminder_time matching HH:MM now and sends them.
    """
    from database import get_all_active_goals
    from notifier import send_reminder

    now_hhmm = time.strftime("%H:%M")
    goals = get_all_active_goals()

    for goal in goals:
        if goal["reminder_time"] == now_hhmm:
            logger.info(
                f"Firing reminder for goal #{goal['id']} "
                f"({goal['title']}) → {goal['user_name']}"
            )
            try:
                payload = _build_reminder_payload(dict(goal))
                send_reminder(
                    user_name=payload["user_name"],
                    email=payload["email"],
                    phone=payload["phone"],
                    subject=payload["subject"],
                    message=payload["message"],
                )
            except Exception as e:
                logger.error(f"Reminder failed for goal #{goal['id']}: {e}")


def start_scheduler():
    """Start the background scheduler and block until Ctrl+C."""
    scheduler = BackgroundScheduler()

    # Check every minute if any goal reminder should fire now
    scheduler.add_job(
        fire_reminders,
        trigger=CronTrigger(minute="*"),   # every minute
        id="arambh_reminder_check",
        replace_existing=True,
        max_instances=1,
        misfire_grace_time=30,
    )

    scheduler.start()
    logger.info("🌺 Arambh scheduler started — press Ctrl+C to stop")

    try:
        while True:
            time.sleep(30)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        logger.info("Scheduler stopped.")


if __name__ == "__main__":
    from database import init_db
    init_db()
    start_scheduler()
