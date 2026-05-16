"""
models/smart_time_model.py
Uses K-Means clustering on a user's past check-in hours to find
the optimal daily reminder time.
"""

import os
import pickle
import numpy as np
from datetime import datetime
from sklearn.cluster import KMeans

MODEL_DIR = os.path.dirname(__file__)


def _hour_to_circular(hour: float) -> tuple[float, float]:
    """Convert hour (0-23) to (sin, cos) so 23:00 and 01:00 are close."""
    angle = 2 * np.pi * hour / 24
    return np.sin(angle), np.cos(angle)


def find_best_reminder_hour(logged_hours: list[float]) -> int:
    """
    Given a list of hours (e.g. [7.5, 8.0, 7.0, 20.5, 7.25]),
    cluster them and return the centroid hour of the largest cluster.

    Falls back to 8 AM if fewer than 5 data points.
    """
    if len(logged_hours) < 5:
        return 8  # Sensible default

    # Circular encoding so midnight wraps correctly
    X = np.array([_hour_to_circular(h) for h in logged_hours])

    n_clusters = min(3, len(logged_hours))
    km = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    km.fit(X)

    # Find the largest cluster
    labels = km.labels_
    counts = np.bincount(labels)
    dominant = int(np.argmax(counts))
    centroid_sin, centroid_cos = km.cluster_centers_[dominant]

    # Convert back to hour
    angle = np.arctan2(centroid_sin, centroid_cos)
    hour_float = (angle * 24 / (2 * np.pi)) % 24
    return int(round(hour_float)) % 24


def get_activity_pattern(logged_hours: list[float]) -> dict:
    """
    Classify when a user is most active.
    Returns a dict with best_hour, pattern_label, and all cluster hours.
    """
    best_hour = find_best_reminder_hour(logged_hours)

    if 5 <= best_hour < 12:
        pattern = "morning bird 🌅"
    elif 12 <= best_hour < 17:
        pattern = "afternoon achiever ☀️"
    elif 17 <= best_hour < 21:
        pattern = "evening warrior 🌆"
    else:
        pattern = "night owl 🌙"

    return {
        "best_reminder_hour": best_hour,
        "best_reminder_time": f"{best_hour:02d}:00",
        "pattern": pattern,
        "data_points": len(logged_hours),
    }


def extract_log_hours_from_db(goal_id: int) -> list[float]:
    """Pull logged_at timestamps from DB and return as list of decimal hours."""
    try:
        from database import get_logs_for_goal
        rows = get_logs_for_goal(goal_id)
        hours = []
        for r in rows:
            try:
                dt = datetime.fromisoformat(r["logged_at"])
                hours.append(dt.hour + dt.minute / 60)
            except Exception:
                pass
        return hours
    except Exception:
        return []


def recommend_reminder_time(goal_id: int, fallback_hour: int = 8) -> str:
    """
    Full pipeline: fetch logs → cluster → return HH:MM string.
    """
    hours = extract_log_hours_from_db(goal_id)
    if not hours:
        return f"{fallback_hour:02d}:00"
    best = find_best_reminder_hour(hours)
    return f"{best:02d}:00"


if __name__ == "__main__":
    # Demo with synthetic check-in times
    sample_hours = [7.1, 7.5, 7.0, 8.0, 7.3, 20.5, 7.2, 6.9, 7.8, 7.4]
    result = get_activity_pattern(sample_hours)
    print("Activity pattern analysis:")
    for k, v in result.items():
        print(f"  {k}: {v}")
