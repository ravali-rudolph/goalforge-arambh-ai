"""
notifier.py — Send reminders via Email, Desktop pop-up, and SMS (Twilio).
Configure credentials in config.py or environment variables.
"""

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# ── Config (edit these or set as environment variables) ───────────────────────

EMAIL_HOST     = os.getenv("ARAMBH_EMAIL_HOST",     "smtp.gmail.com")
EMAIL_PORT     = int(os.getenv("ARAMBH_EMAIL_PORT", "587"))
EMAIL_USER     = os.getenv("ARAMBH_EMAIL_USER",     "")   # your Gmail address
EMAIL_PASSWORD = os.getenv("ARAMBH_EMAIL_PASSWORD", "")   # Gmail App Password

TWILIO_SID     = os.getenv("TWILIO_ACCOUNT_SID",   "")
TWILIO_TOKEN   = os.getenv("TWILIO_AUTH_TOKEN",     "")
TWILIO_FROM    = os.getenv("TWILIO_FROM_NUMBER",    "")   # e.g. +12025551234


# ── Email ─────────────────────────────────────────────────────────────────────

def send_email(to_address: str, subject: str, body: str) -> bool:
    """
    Send a plain-text reminder email.
    Requires ARAMBH_EMAIL_USER and ARAMBH_EMAIL_PASSWORD env vars.
    For Gmail, generate an App Password at:
        https://myaccount.google.com/apppasswords
    """
    if not EMAIL_USER or not EMAIL_PASSWORD:
        print("⚠️  Email not configured — skipping email notification.")
        print(f"   Would have sent to {to_address}: {subject}")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = EMAIL_USER
        msg["To"]      = to_address

        html_body = f"""
        <html><body style="font-family:sans-serif;padding:24px;max-width:520px">
          <h2 style="color:#6C63FF">🌺 Arambh — Begin to Become</h2>
          <div style="white-space:pre-line;font-size:15px;line-height:1.7">{body}</div>
          <hr style="margin:24px 0;border:none;border-top:1px solid #eee">
          <p style="font-size:12px;color:#999">
            You're receiving this because you set a goal in Arambh.
          </p>
        </body></html>
        """

        msg.attach(MIMEText(body,      "plain"))
        msg.attach(MIMEText(html_body, "html"))

        with smtplib.SMTP(EMAIL_HOST, EMAIL_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(EMAIL_USER, EMAIL_PASSWORD)
            server.sendmail(EMAIL_USER, to_address, msg.as_string())

        print(f"✅ Email sent → {to_address}")
        return True

    except Exception as e:
        print(f"❌ Email error: {e}")
        return False


# ── Desktop notification ───────────────────────────────────────────────────────

def send_desktop_notification(title: str, message: str) -> bool:
    """
    Show a desktop pop-up using plyer.
    Works on Windows, macOS, and Linux (requires libnotify on Linux).
    """
    try:
        from plyer import notification
        notification.notify(
            title=title,
            message=message[:256],   # plyer truncates long messages
            app_name="Arambh",
            timeout=10,
        )
        print(f"✅ Desktop notification sent: {title}")
        return True
    except ImportError:
        print("⚠️  plyer not installed — run: pip install plyer")
        return False
    except Exception as e:
        print(f"⚠️  Desktop notification error: {e}")
        return False


# ── SMS via Twilio ────────────────────────────────────────────────────────────

def send_sms(to_phone: str, message: str) -> bool:
    """
    Send an SMS via Twilio.
    Sign up free at https://twilio.com — you get a free trial number.
    Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER env vars.
    """
    if not TWILIO_SID or not TWILIO_TOKEN or not TWILIO_FROM:
        print("⚠️  Twilio not configured — skipping SMS.")
        print(f"   Would have sent to {to_phone}: {message[:60]}…")
        return False

    try:
        from twilio.rest import Client
        client = Client(TWILIO_SID, TWILIO_TOKEN)
        sms_msg = client.messages.create(
            body=message[:320],   # SMS limit
            from_=TWILIO_FROM,
            to=to_phone,
        )
        print(f"✅ SMS sent → {to_phone} (SID: {sms_msg.sid})")
        return True
    except ImportError:
        print("⚠️  twilio not installed — run: pip install twilio")
        return False
    except Exception as e:
        print(f"❌ SMS error: {e}")
        return False


# ── Unified dispatcher ─────────────────────────────────────────────────────────

def send_reminder(
    user_name: str,
    email: str,
    phone: str,
    subject: str,
    message: str,
    channels: list[str] = None,
):
    """
    Send a reminder across one or more channels.
    channels: list containing any of ["email", "desktop", "sms"]
    Defaults to ["email", "desktop"].
    """
    if channels is None:
        channels = ["email", "desktop"]

    results = {}
    for channel in channels:
        if channel == "email" and email:
            results["email"] = send_email(email, subject, message)
        elif channel == "desktop":
            results["desktop"] = send_desktop_notification(subject, message[:128])
        elif channel == "sms" and phone:
            sms_text = f"{subject}\n\n{message}"
            results["sms"] = send_sms(phone, sms_text)

    return results


if __name__ == "__main__":
    # Quick sanity test (desktop only — no credentials required)
    send_desktop_notification(
        "🌺 Arambh Test",
        "If you see this, desktop notifications are working!",
    )
