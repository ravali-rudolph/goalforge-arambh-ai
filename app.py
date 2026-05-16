"""
app.py — Flask web application for Arambh.
Run with: python app.py
Then open: http://127.0.0.1:5000
"""

import os
import io
import base64
from datetime import date, timedelta
from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, jsonify, session,
)

import matplotlib
matplotlib.use("Agg")   # non-interactive backend — must be before pyplot import
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

from database import (
    init_db, add_user, get_user, get_all_users,
    add_goal, get_goals_for_user, deactivate_goal,
    log_goal, get_streak, get_completion_rate, get_logs_for_goal,
    get_all_active_goals,
)
from models.consistency_model import predict_skip_risk, train as train_model
from models.smart_time_model import get_activity_pattern, extract_log_hours_from_db
from models.motivator import generate_message

app = Flask(__name__)
app.secret_key = os.getenv("ARAMBH_SECRET_KEY", "arambh-secret-2024")

CATEGORIES = [
    "gym", "dance", "coding", "singing", "exercise",
    "reading", "meditation", "running", "yoga", "other",
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_goal_summary(goal_id: int, category: str, user_name: str = "") -> dict:
    streak          = get_streak(goal_id)
    completion_rate = get_completion_rate(goal_id, 30)
    logs            = get_logs_for_goal(goal_id)
    skip_last_7     = sum(1 for l in logs
                          if l["log_date"] >= str(date.today() - timedelta(days=7))
                          and not l["completed"])
    record = {
        "streak":           streak,
        "completion_rate":  completion_rate,
        "days_since_start": max(len(logs), 1),
        "category":         category,
        "total_logs":       len(logs),
        "skip_last_7":      skip_last_7,
    }
    risk    = predict_skip_risk(record)
    message = generate_message(category, streak, risk["risk_level"], user_name)
    return {
        "streak":      streak,
        "rate":        round(completion_rate * 100, 1),
        "risk":        risk,
        "message":     message,
        "total_logs":  len(logs),
    }


def _make_heatmap(goal_id: int) -> str:
    """Render a 10-week streak heatmap and return it as a base64 PNG string."""
    logs = get_logs_for_goal(goal_id)
    log_map = {l["log_date"]: l["completed"] for l in logs}

    today = date.today()
    # Build 70-day grid (10 weeks × 7 days)
    days = [(today - timedelta(days=69 - i)) for i in range(70)]

    weeks = [days[i:i+7] for i in range(0, 70, 7)]
    data  = [[log_map.get(str(d), -1) for d in week] for week in weeks]
    data  = np.array(data).T   # shape (7, 10)

    cmap = matplotlib.colors.ListedColormap(["#ebedf0", "#9be9a8", "#40c463", "#216e39"])
    bounds = [-1.5, -0.5, 0.5, 1.5]
    norm = matplotlib.colors.BoundaryNorm(bounds, cmap.N)

    fig, ax = plt.subplots(figsize=(7, 2))
    ax.imshow(data, aspect="auto", cmap=cmap, norm=norm, interpolation="nearest")

    ax.set_yticks(range(7))
    ax.set_yticklabels(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], fontsize=7)
    ax.set_xticks([])
    ax.set_title("Last 10 weeks", fontsize=8, pad=4)

    for spine in ax.spines.values():
        spine.set_visible(False)

    legend_patches = [
        mpatches.Patch(color="#ebedf0", label="No data"),
        mpatches.Patch(color="#9be9a8", label="Skipped"),
        mpatches.Patch(color="#216e39", label="Done"),
    ]
    ax.legend(handles=legend_patches, loc="lower right",
              fontsize=6, frameon=False, ncol=3)

    plt.tight_layout(pad=0.4)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode()


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    users = get_all_users()
    return render_template("index.html", users=users)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name  = request.form["name"].strip()
        email = request.form["email"].strip()
        phone = request.form.get("phone", "").strip()
        if not name or not email:
            flash("Name and email are required.", "error")
            return redirect(url_for("register"))
        try:
            uid = add_user(name, email, phone)
            session["user_id"]   = uid
            session["user_name"] = name
            flash(f"Welcome to Arambh, {name}! 🌺", "success")
            return redirect(url_for("dashboard", user_id=uid))
        except Exception:
            flash("Email already registered.", "error")
            return redirect(url_for("register"))
    return render_template("register.html")


@app.route("/dashboard/<int:user_id>")
def dashboard(user_id: int):
    user  = get_user(user_id)
    if not user:
        flash("User not found.", "error")
        return redirect(url_for("index"))
    goals = get_goals_for_user(user_id)

    goal_data = []
    for g in goals:
        summary  = _get_goal_summary(g["id"], g["category"], user["name"])
        heatmap  = _make_heatmap(g["id"])
        hours    = extract_log_hours_from_db(g["id"])
        pattern  = get_activity_pattern(hours) if hours else {}
        goal_data.append({
            "goal":    dict(g),
            "summary": summary,
            "heatmap": heatmap,
            "pattern": pattern,
        })

    return render_template(
        "dashboard.html",
        user=dict(user),
        goal_data=goal_data,
        categories=CATEGORIES,
    )


@app.route("/add_goal/<int:user_id>", methods=["POST"])
def add_goal_route(user_id: int):
    title         = request.form["title"].strip()
    category      = request.form["category"]
    reminder_time = request.form["reminder_time"]
    if not title:
        flash("Goal title cannot be empty.", "error")
        return redirect(url_for("dashboard", user_id=user_id))
    add_goal(user_id, title, category, reminder_time)
    flash(f"Goal '{title}' added! 🎯", "success")
    return redirect(url_for("dashboard", user_id=user_id))


@app.route("/log/<int:goal_id>/<int:user_id>", methods=["POST"])
def log_today(goal_id: int, user_id: int):
    completed = request.form.get("completed", "1") == "1"
    log_goal(goal_id, completed)
    status = "✅ Logged as done!" if completed else "📝 Marked as skipped."
    flash(status, "success" if completed else "warning")
    return redirect(url_for("dashboard", user_id=user_id))


@app.route("/remove_goal/<int:goal_id>/<int:user_id>", methods=["POST"])
def remove_goal(goal_id: int, user_id: int):
    deactivate_goal(goal_id)
    flash("Goal removed.", "info")
    return redirect(url_for("dashboard", user_id=user_id))


@app.route("/api/predict/<int:goal_id>")
def api_predict(goal_id: int):
    """JSON endpoint for the consistency predictor."""
    logs            = get_logs_for_goal(goal_id)
    streak          = get_streak(goal_id)
    completion_rate = get_completion_rate(goal_id, 30)
    skip_last_7     = sum(1 for l in logs
                          if l["log_date"] >= str(date.today() - timedelta(days=7))
                          and not l["completed"])
    record = {
        "streak": streak, "completion_rate": completion_rate,
        "days_since_start": max(len(logs), 1), "category": "other",
        "total_logs": len(logs), "skip_last_7": skip_last_7,
    }
    return jsonify(predict_skip_risk(record))


@app.route("/train", methods=["POST"])
def retrain():
    """Trigger model retraining from the dashboard."""
    train_model()
    flash("✅ ML model retrained successfully!", "success")
    return redirect(request.referrer or url_for("index"))


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
