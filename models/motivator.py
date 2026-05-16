"""
models/motivator.py
Generates personalized motivational messages based on:
  - streak length
  - risk level (from consistency model)
  - goal category
  - day of week
"""

import random
from datetime import date

# ── Message banks ─────────────────────────────────────────────────────────────

_MESSAGES = {
    # (risk_level, streak_tier) → list of messages
    ("low", "champion"): [
        "🏆 {streak} days strong! You're an Arambh champion — keep the fire burning!",
        "🔥 {streak}-day streak! You've made this a lifestyle. Today is just another win.",
        "💪 {streak} days of pure commitment. The old you is watching in awe!",
    ],
    ("low", "growing"): [
        "⚡ {streak} days in and you're glowing! Don't break the chain.",
        "🌱 {streak} days of growth! Every rep, every session — it all adds up.",
        "✨ Look at you — {streak} days consistent! Arambh is proud of you.",
    ],
    ("low", "starting"): [
        "🌟 Great start! {streak} day(s) down. The journey begins with exactly this.",
        "👣 One step at a time — {streak} day(s) in. You've already beaten yesterday's you.",
        "🚀 {streak} day(s) logged. The hardest part is starting — and you did it!",
    ],
    ("medium", "champion"): [
        "😤 {streak} days — don't let today break what took so long to build!",
        "🎯 You've come {streak} days. Missing now would hurt more than pushing through.",
        "💥 {streak}-day streak on the line! You know what to do. Go do it.",
    ],
    ("medium", "growing"): [
        "⏰ Hey! {streak} days of effort deserves one more today. Don't stop now.",
        "🤜 {streak} days in — you're in the middle ground. Push through and reach the other side.",
        "🧠 Your brain says skip. Your streak says go. Trust the streak — {streak} days strong!",
    ],
    ("medium", "starting"): [
        "📌 You're just getting started — {streak} day(s) in. This is the moment consistency is built.",
        "🌅 New habits need your care right now. {streak} day(s) — show up today!",
        "💡 The first few days are the hardest. {streak} day(s) down — do not quit now.",
    ],
    ("high", "champion"): [
        "🚨 {streak} day streak at risk! Don't let a bad day erase {streak} great ones.",
        "🔔 ALERT: Your {streak}-day streak needs you RIGHT NOW. Five minutes is all it takes.",
        "😰 {streak} days of work — please don't throw it away today. Even 10 minutes counts!",
    ],
    ("high", "growing"): [
        "🆘 Skipping today breaks your {streak}-day streak. One small session saves it!",
        "⚠️  High risk alert! {streak} days of effort — don't ghost yourself today.",
        "🙏 We see the pattern. {streak} days strong — but today needs YOU to show up.",
    ],
    ("high", "starting"): [
        "🔴 Don't quit in the early days — {streak} day(s) in is the hardest point. Push through!",
        "💔 Missing now means starting over. {streak} day(s) — this is your turning point.",
        "⚡ The skip urge is loudest at the start. Beat it. You have {streak} day(s) to protect.",
    ],
}

_CATEGORY_BOOST = {
    "gym":        "💪 Every rep brings you closer to the body you're building.",
    "dance":      "💃 The music is waiting for you — go move!",
    "coding":     "👨‍💻 One commit a day keeps the impostor syndrome away.",
    "singing":    "🎤 Your voice gets stronger every time you use it.",
    "exercise":   "🏃 Your future self is cheering you on from the finish line.",
    "reading":    "📖 Every page is a new idea waiting to change how you see the world.",
    "meditation": "🧘 Even 5 minutes of stillness can transform your entire day.",
    "running":    "👟 Lace up. The road is calling. You always feel better after.",
    "yoga":       "🌿 Your mat is waiting — show up for your body and mind.",
    "other":      "🌟 Small actions repeated daily lead to extraordinary results.",
}

_WEEKDAY_NOTES = {
    0: "Fresh week, fresh energy — Monday is your launchpad 🚀",
    1: "Tuesday momentum — you started yesterday, keep it rolling!",
    2: "Midweek check-in — you're halfway there 💪",
    3: "Thursday grind — the weekend is almost yours. Earn it!",
    4: "Friday push — finish the week strong, no regrets 🔥",
    5: "Saturday is for champions who don't take days off 🏆",
    6: "Sunday reset — a strong session now sets the tone for the whole week 🌅",
}


def _get_streak_tier(streak: int) -> str:
    if streak >= 21:
        return "champion"
    elif streak >= 7:
        return "growing"
    else:
        return "starting"


def generate_message(
    category: str,
    streak: int,
    risk_level: str = "low",
    user_name: str = "",
) -> str:
    """
    Generate a full motivational message.

    Args:
        category:   goal category (gym, dance, coding, …)
        streak:     current streak in days
        risk_level: "low" | "medium" | "high" (from consistency model)
        user_name:  user's first name for personalisation

    Returns:
        A multi-line motivational message string.
    """
    risk_level = risk_level if risk_level in ("low", "medium", "high") else "medium"
    tier = _get_streak_tier(streak)
    key = (risk_level, tier)

    # Pick main message
    pool = _MESSAGES.get(key, _MESSAGES[("medium", "starting")])
    main_msg = random.choice(pool).format(streak=streak)

    # Category-specific line
    cat = category.lower() if category else "other"
    cat_line = _CATEGORY_BOOST.get(cat, _CATEGORY_BOOST["other"])

    # Day-of-week line
    day_note = _WEEKDAY_NOTES[date.today().weekday()]

    # Salutation
    name_part = f"Hey {user_name}! " if user_name else ""

    lines = [
        f"{name_part}{main_msg}",
        "",
        cat_line,
        "",
        f"📅 {day_note}",
        "",
        "— Arambh: Begin to Become 🌺",
    ]
    return "\n".join(lines)


def get_subject_line(category: str, streak: int, risk_level: str) -> str:
    """Short subject line for email/SMS."""
    tier = _get_streak_tier(streak)
    if risk_level == "high":
        return f"🚨 Your {streak}-day {category} streak needs you TODAY!"
    elif risk_level == "medium":
        return f"⏰ Reminder: Keep your {category} streak alive ({streak} days)"
    else:
        return f"🔥 {streak}-day {category} streak — you're on fire!"


if __name__ == "__main__":
    msg = generate_message(
        category="gym",
        streak=15,
        risk_level="medium",
        user_name="Priya",
    )
    print(msg)
    print()
    print("Subject:", get_subject_line("gym", 15, "medium"))
