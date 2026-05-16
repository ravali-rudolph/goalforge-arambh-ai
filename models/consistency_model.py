""""
models/consistency_model.py
Predicts whether a user is likely to SKIP their goal tomorrow.
Uses Random Forest trained on streak and log-pattern features.
"""

import os
import pickle
import numpy as np
import pandas as pd
from datetime import date, timedelta
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
from sklearn.preprocessing import LabelEncoder

MODEL_PATH = os.path.join(os.path.dirname(__file__), "consistency_model.pkl")
ENCODER_PATH = os.path.join(os.path.dirname(__file__), "category_encoder.pkl")

CATEGORY_LIST = [
    "gym", "dance", "coding", "singing", "exercise",
    "reading", "meditation", "running", "yoga", "other",
]


def _build_features(record: dict) -> list:
    """
    Turn a goal-log record into a numeric feature vector.
    Features:
        0  streak          — current consecutive days
        1  completion_rate — last-30-day hit rate (0-1)
        2  days_since_start— how old is this goal
        3  category_enc   — label-encoded goal category
        4  day_of_week    — 0=Mon … 6=Sun
        5  total_logs     — total days logged so far
        6  skip_last_7    — skips in last 7 days
    """
    return [
        record.get("streak", 0),
        record.get("completion_rate", 0.5),
        record.get("days_since_start", 1),
        record.get("category_enc", 0),
        record.get("day_of_week", date.today().weekday()),
        record.get("total_logs", 1),
        record.get("skip_last_7", 0),
    ]


def generate_synthetic_data(n_samples: int = 800) -> pd.DataFrame:
    """
    Generate synthetic training data so the model works out-of-the-box
    even before real user data accumulates.
    The label (will_skip) is set by a plausible rule so the model learns
    meaningful patterns.
    """
    rng = np.random.default_rng(42)
    categories = rng.integers(0, len(CATEGORY_LIST), n_samples)
    streaks = rng.integers(0, 90, n_samples)
    completion_rates = rng.uniform(0.1, 1.0, n_samples)
    days_since_start = rng.integers(1, 180, n_samples)
    day_of_week = rng.integers(0, 7, n_samples)
    total_logs = streaks + rng.integers(0, 30, n_samples)
    skip_last_7 = rng.integers(0, 8, n_samples)

    # Rule: higher risk if low completion rate OR long streak broken recently
    skip_prob = (
        0.6 * (1 - completion_rates)
        + 0.2 * (skip_last_7 / 7)
        + 0.1 * (day_of_week >= 5).astype(float)          # weekends riskier
        + 0.1 * (streaks < 3).astype(float)               # early days risky
    )
    will_skip = (rng.uniform(0, 1, n_samples) < skip_prob).astype(int)

    return pd.DataFrame({
        "streak": streaks,
        "completion_rate": completion_rates,
        "days_since_start": days_since_start,
        "category_enc": categories,
        "day_of_week": day_of_week,
        "total_logs": total_logs,
        "skip_last_7": skip_last_7,
        "will_skip": will_skip,
    })


def train(df: pd.DataFrame = None):
    """Train and persist the model. Uses synthetic data if df is None."""
    if df is None:
        df = generate_synthetic_data()

    feature_cols = [
        "streak", "completion_rate", "days_since_start",
        "category_enc", "day_of_week", "total_logs", "skip_last_7",
    ]
    X = df[feature_cols].values
    y = df["will_skip"].values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    clf = RandomForestClassifier(
        n_estimators=150,
        max_depth=8,
        class_weight="balanced",
        random_state=42,
    )
    clf.fit(X_train, y_train)

    print("=== Consistency Model — Evaluation ===")
    print(classification_report(y_test, clf.predict(X_test),
                                 target_names=["Will complete", "Will skip"]))

    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(clf, f)

    # Save the category list as a simple encoder reference
    le = LabelEncoder().fit(CATEGORY_LIST)
    with open(ENCODER_PATH, "wb") as f:
        pickle.dump(le, f)

    print(f"✅ Model saved → {MODEL_PATH}")
    return clf


def load_model():
    if not os.path.exists(MODEL_PATH):
        print("⚙️  No saved model found — training now...")
        return train()
    with open(MODEL_PATH, "rb") as f:
        return pickle.load(f)


def predict_skip_risk(goal_record: dict) -> dict:
    """
    Predict dropout risk for a single goal.

    goal_record keys:
        streak, completion_rate, days_since_start,
        category (string), total_logs, skip_last_7

    Returns:
        {
            "will_skip": bool,
            "risk_score": float,   # 0 = low risk, 1 = certain skip
            "risk_level": str,     # "low" | "medium" | "high"
        }
    """
    clf = load_model()

    # Encode category
    try:
        with open(ENCODER_PATH, "rb") as f:
            le = pickle.load(f)
        cat = goal_record.get("category", "other").lower()
        cat = cat if cat in CATEGORY_LIST else "other"
        goal_record["category_enc"] = int(le.transform([cat])[0])
    except Exception:
        goal_record["category_enc"] = 0

    goal_record.setdefault("day_of_week", date.today().weekday())

    features = np.array([_build_features(goal_record)], dtype=float)
    risk_score = float(clf.predict_proba(features)[0][1])
    will_skip = risk_score >= 0.5

    if risk_score < 0.35:
        risk_level = "low"
    elif risk_score < 0.60:
        risk_level = "medium"
    else:
        risk_level = "high"

    return {
        "will_skip": will_skip,
        "risk_score": round(risk_score, 3),
        "risk_level": risk_level,
    }


if __name__ == "__main__":
    train()
    sample = {
        "streak": 2,
        "completion_rate": 0.4,
        "days_since_start": 10,
        "category": "gym",
        "total_logs": 4,
        "skip_last_7": 3,
    }
    result = predict_skip_risk(sample)
    print("Sample prediction:", result)