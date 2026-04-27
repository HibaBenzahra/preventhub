import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


def _is_mock(channel: str) -> bool:
    key = f"MOCK_{channel.upper()}"
    return os.getenv(key, "true").lower() != "false"


def send_email(to: str, subject: str, body: str) -> dict:
    if _is_mock("email"):
        print(f"[MOCK EMAIL] To: {to} | Subject: {subject}")
        return {"channel": "email", "status": "mock", "recipient": to}

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = os.getenv("SMTP_FROM", "noreply@preventhub.ma")
        msg["To"] = to
        msg.attach(MIMEText(body, "plain"))

        host = os.getenv("SMTP_HOST", "smtp.gmail.com")
        port = int(os.getenv("SMTP_PORT", "587"))
        user = os.getenv("SMTP_USER", "")
        password = os.getenv("SMTP_PASS", "")

        with smtplib.SMTP(host, port, timeout=10) as smtp:
            smtp.starttls()
            smtp.login(user, password)
            smtp.send_message(msg)

        return {"channel": "email", "status": "sent", "recipient": to}
    except Exception as exc:
        return {"channel": "email", "status": "failed", "error": str(exc), "recipient": to}


def send_sms(phone: str, body: str) -> dict:
    if _is_mock("sms"):
        print(f"[MOCK SMS] To: {phone} | Body: {body[:60]}...")
        return {"channel": "sms", "status": "mock", "recipient": phone}
    # Plug in Twilio / OVH SMS here
    return {"channel": "sms", "status": "failed", "error": "No SMS provider configured", "recipient": phone}


def send_push(citizen_id: str, subject: str, body: str) -> dict:
    if _is_mock("push"):
        print(f"[MOCK PUSH] To citizen: {citizen_id} | Subject: {subject}")
        return {"channel": "push", "status": "mock", "recipient": citizen_id}
    # Plug in Firebase FCM / OneSignal here
    return {"channel": "push", "status": "failed", "error": "No push provider configured", "recipient": citizen_id}


def dispatch(citizen: dict, subject: str, body: str) -> dict:
    channel = citizen.get("preferred_channel", "email")
    if channel == "email" and citizen.get("email"):
        return send_email(citizen["email"], subject, body)
    if channel == "sms" and citizen.get("phone"):
        return send_sms(citizen["phone"], body)
    # Push or fallback
    return send_push(citizen.get("id", citizen.get("citizen_id", "unknown")), subject, body)
