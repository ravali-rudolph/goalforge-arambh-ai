"""
cli.py — Command-line interface for Arambh (no browser required).
Usage:
    python cli.py setup          — initialise DB + train model
    python cli.py register       — add a new user
    python cli.py add_goal       — add a goal for a user
    python cli.py log            — log today's activity
    python cli.py status         — show streaks and risk for all goals
    python cli.py run_scheduler  — start the reminder scheduler
"""

import sys
from datetime import date

DIVIDER = "─" * 50


def cmd_setup():
    from database import init_db
    from models.consistency_model import train
    init_db()
    train()
    print("\n✅ Arambh is ready! Run: python cli.py register")


def cmd_register():
    print("\n🌺 Register a new user")
    print(DIVIDER)
    name  = input("Your name: ").strip()
    email = input("Email:     ").strip()
    phone = input("Phone (optional, press Enter to skip): ").strip()
    if not name or not email:
        print("❌ Name and email are required.")
        return
    from database import add_user
    uid = add_user(name, email, phone)
    print(f"\n✅ Registered! Your user ID is: {uid}")
    print("   Use this ID with other commands.\n")


def cmd_add_goal():
    print("\n🎯 Add a new goal")
    print(DIVIDER)
    uid   = int(input("Your user ID: ").strip())
    title = input("Goal title (e.g. 'Morning gym'): ").strip()
    cats  = ["gym","dance","coding","singing","exercise",
             "reading","meditation","running","yoga","other"]
    print("Categories:", ", ".join(f"{i+1}.{c}" for i,c in enumerate(cats)))
    cat_idx = int(input("Choose category number: ").strip()) - 1
    category = cats[cat_idx] if 0 <= cat_idx < len(cats) else "other"
    remind_time = input("Daily reminder time (HH:MM, e.g. 07:30): ").strip() or "08:00"
    from database import add_goal
    gid = add_goal(uid, title, category, remind_time)
    print(f"\n✅ Goal added (ID: {gid})! Reminder set for {remind_time} every day.\n")


def cmd_log():
    print("\n📋 Log today's activity")
    print(DIVIDER)
    goal_id = int(input("Goal ID to log: ").strip())
    done = input("Completed today? (y/n): ").strip().lower() == "y"
    from database import log_goal, get_streak
    log_goal(goal_id, done)
    streak = get_streak(goal_id)
    if done:
        print(f"\n✅ Logged! Current streak: {streak} day(s) 🔥\n")
    else:
        print(f"\n📝 Marked as skipped. Streak: {streak} day(s).\n")


def cmd_status():
    print("\n📊 Goal Status Report")
    print(DIVIDER)
    uid = int(input("Your user ID: ").strip())
    from database import get_goals_for_user, get_streak, get_completion_rate, get_logs_for_goal
    from models.consistency_model import predict_skip_risk
    from models.motivator import generate_message
    from database import get_user

    user  = get_user(uid)
    goals = get_goals_for_user(uid)

    if not goals:
        print("No active goals found. Run: python cli.py add_goal")
        return

    print(f"\nHello, {user['name']}!\n")
    for g in goals:
        streak = get_streak(g["id"])
        rate   = get_completion_rate(g["id"], 30)
        logs   = get_logs_for_goal(g["id"])
        skip7  = sum(1 for l in logs
                     if l["log_date"] >= str(date.fromordinal(date.today().toordinal()-7))
                     and not l["completed"])
        record = {
            "streak": streak, "completion_rate": rate,
            "days_since_start": max(len(logs), 1), "category": g["category"],
            "total_logs": len(logs), "skip_last_7": skip7,
        }
        risk = predict_skip_risk(record)
        msg  = generate_message(g["category"], streak, risk["risk_level"], user["name"])

        print(f"  🎯  {g['title']} [{g['category']}]  (ID: {g['id']})")
        print(f"      Streak: {streak} days  |  30-day rate: {rate*100:.0f}%  |  Risk: {risk['risk_level'].upper()}")
        print(f"      Score:  {risk['risk_score']:.2f}")
        print()
        print(msg)
        print(DIVIDER)


def cmd_run_scheduler():
    print("\n⏰ Starting Arambh reminder scheduler...")
    print("   Press Ctrl+C to stop.\n")
    from scheduler import start_scheduler
    start_scheduler()


COMMANDS = {
    "setup":         cmd_setup,
    "register":      cmd_register,
    "add_goal":      cmd_add_goal,
    "log":           cmd_log,
    "status":        cmd_status,
    "run_scheduler": cmd_run_scheduler,
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print("🌺 Arambh CLI — Begin to Become")
        print(DIVIDER)
        print("Usage: python cli.py <command>")
        print("\nCommands:")
        for cmd, fn in COMMANDS.items():
            print(f"  {cmd:<16} — {fn.__doc__.strip().splitlines()[0]}")
        sys.exit(0)

    COMMANDS[sys.argv[1]]()
