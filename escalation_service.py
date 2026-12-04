"""
CRITICAL escalation: sent when the driver's eyes stay closed past the
critical threshold.

Channels (each one is skipped cleanly when it is not configured):
  - Telegram : snapshot photo + message to every linked contact
  - SMS      : Twilio REST API to every saved contact number
  - Email    : Gmail SMTP with the snapshot attached
"""

import logging
import os
import re
import smtplib
import ssl
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from email.message import EmailMessage

import requests

from database import (
    get_emergency_contacts,
    get_linked_emergency_contacts
)

from notification_service import (
    TELEGRAM_API,
    build_maps_link,
    send_telegram_message
)


logger = logging.getLogger("EscalationService")

REQUEST_TIMEOUT = 15

SEND_PHOTO = (
    os.getenv("INCIDENT_SEND_PHOTO", "true").strip().lower() != "false"
)

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
TWILIO_FROM_NUMBER = os.getenv("TWILIO_FROM_NUMBER", "").strip()


# ============================================================
# HELPERS
# ============================================================

def normalize_phone(mobile):
    """Return an E.164 number, defaulting 10-digit Indian numbers to +91."""

    if not mobile:
        return None

    number = re.sub(r"[\s\-()]", "", str(mobile))

    if re.fullmatch(r"[6-9][0-9]{9}", number):
        return "+91" + number

    if re.fullmatch(r"91[6-9][0-9]{9}", number):
        return "+" + number

    if re.fullmatch(r"\+[1-9][0-9]{9,14}", number):
        return number

    return None


def build_message(driver_name, closed_seconds, location, incident_id):
    name = str(driver_name or "Driver").strip() or "Driver"
    now = datetime.now().strftime("%d-%m-%Y %I:%M:%S %p")

    message = (
        "CRITICAL DROWSINESS ESCALATION\n\n"
        f"Driver: {name}\n"
        f"The driver's eyes have stayed closed for {closed_seconds:.0f} "
        "seconds.\n"
        f"Time: {now}\n"
    )

    if incident_id:
        message += f"Incident #{incident_id}\n"

    message += "\nPlease call the driver immediately."

    maps_link = build_maps_link(location)

    if maps_link:
        message += f"\n\nLast known location:\n{maps_link}"
    else:
        message += "\n\nGPS location is unavailable."

    return message


# ============================================================
# TELEGRAM
# ============================================================

def _send_telegram_photo(chat_id, photo_bytes, caption):
    if not TELEGRAM_API or not chat_id:
        return False

    try:
        response = requests.post(
            f"{TELEGRAM_API}/sendPhoto",
            data={
                "chat_id": chat_id,
                "caption": caption[:1000]
            },
            files={
                "photo": ("snapshot.jpg", photo_bytes, "image/jpeg")
            },
            timeout=REQUEST_TIMEOUT
        )

        return bool(response.ok and response.json().get("ok"))

    except Exception:
        logger.exception("Telegram photo delivery failed.")
        return False


def _telegram_channel(user_id, message, photo_bytes):
    try:
        contacts = [
            dict(contact)
            for contact in get_linked_emergency_contacts(user_id)
        ]
    except Exception:
        logger.exception("Could not load Telegram contacts.")
        return {"channel": "Telegram", "success": False, "sent": 0}

    chat_ids = [
        contact.get("telegram_chat_id")
        for contact in contacts
        if contact.get("telegram_chat_id")
    ]

    if not chat_ids:
        return {
            "channel": "Telegram",
            "success": False,
            "sent": 0,
            "status": "no_linked_contacts"
        }

    def deliver(chat_id):
        if SEND_PHOTO and photo_bytes:
            if _send_telegram_photo(chat_id, photo_bytes, message):
                return True

        return send_telegram_message(chat_id, message)

    with ThreadPoolExecutor(max_workers=min(8, len(chat_ids))) as pool:
        results = list(pool.map(deliver, chat_ids))

    sent = sum(1 for result in results if result)

    return {"channel": "Telegram", "success": sent > 0, "sent": sent}


# ============================================================
# SMS (TWILIO)
# ============================================================

def sms_configured():
    return bool(
        TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and TWILIO_FROM_NUMBER
    )


def _send_twilio_sms(to_number, body):
    try:
        response = requests.post(
            "https://api.twilio.com/2010-04-01/Accounts/"
            f"{TWILIO_ACCOUNT_SID}/Messages.json",
            auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN),
            data={
                "From": TWILIO_FROM_NUMBER,
                "To": to_number,
                "Body": body[:1500]
            },
            timeout=REQUEST_TIMEOUT
        )

        if response.status_code not in (200, 201):
            logger.warning(
                "Twilio SMS failed. HTTP %s", response.status_code
            )
            return False

        return True

    except Exception:
        logger.exception("Twilio SMS request failed.")
        return False


def _sms_channel(user_id, message):
    if not sms_configured():
        return {
            "channel": "SMS",
            "success": False,
            "sent": 0,
            "status": "not_configured"
        }

    try:
        contacts = [
            dict(contact)
            for contact in get_emergency_contacts(user_id)
        ]
    except Exception:
        logger.exception("Could not load SMS contacts.")
        return {"channel": "SMS", "success": False, "sent": 0}

    numbers = []

    for contact in contacts:
        number = normalize_phone(contact.get("mobile"))

        if number and number not in numbers:
            numbers.append(number)

    if not numbers:
        return {
            "channel": "SMS",
            "success": False,
            "sent": 0,
            "status": "no_valid_numbers"
        }

    with ThreadPoolExecutor(max_workers=min(8, len(numbers))) as pool:
        results = list(
            pool.map(lambda number: _send_twilio_sms(number, message), numbers)
        )

    sent = sum(1 for result in results if result)

    return {"channel": "SMS", "success": sent > 0, "sent": sent}


# ============================================================
# EMAIL
# ============================================================

def _email_channel(driver_name, message, photo_bytes):
    try:
        import email_service
    except Exception:
        logger.exception("Email service could not be loaded.")
        return {"channel": "Email", "success": False}

    sender = email_service.GMAIL_SENDER
    password = email_service.GMAIL_APP_PASSWORD

    recipients = [
        address
        for address in email_service.EMERGENCY_EMAILS
        if email_service.validate_email(address)
    ]

    if not sender or not password or not recipients:
        return {
            "channel": "Email",
            "success": False,
            "status": "not_configured"
        }

    email = EmailMessage()
    email["Subject"] = f"CRITICAL: {driver_name} may have fallen asleep"
    email["From"] = sender
    email["To"] = ", ".join(recipients)
    email.set_content(message)

    if photo_bytes:
        email.add_attachment(
            photo_bytes,
            maintype="image",
            subtype="jpeg",
            filename="incident_snapshot.jpg"
        )

    try:
        context = ssl.create_default_context()

        with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(sender, password)

            refused = server.send_message(email)

        return {"channel": "Email", "success": not refused}

    except Exception:
        logger.exception("Escalation email failed.")
        return {"channel": "Email", "success": False}


# ============================================================
# ESCALATE
# ============================================================

def escalate(
    user_id,
    driver_name,
    closed_seconds,
    location,
    incident_id,
    photo_bytes
):
    """Run every channel in parallel and return a list of results."""

    message = build_message(
        driver_name,
        closed_seconds,
        location,
        incident_id
    )

    with ThreadPoolExecutor(max_workers=3) as pool:
        telegram_future = pool.submit(
            _telegram_channel, user_id, message, photo_bytes
        )
        sms_future = pool.submit(_sms_channel, user_id, message)
        email_future = pool.submit(
            _email_channel, driver_name, message, photo_bytes
        )

        return [
            telegram_future.result(),
            sms_future.result(),
            email_future.result()
        ]