import logging
import smtplib
import ssl
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from email.message import EmailMessage

from database import (
    get_driver_location,
    get_linked_emergency_contacts
)

from notification_service import (
    build_maps_link,
    send_telegram_message
)


logger = logging.getLogger("SOSService")

# A driver cannot trigger SOS again within this many seconds.
COOLDOWN_SECONDS = 20

_last_sos = {}
_lock = threading.Lock()


# ============================================================
# LOCATION
# ============================================================

def _valid_coordinates(latitude, longitude, accuracy=None):
    try:
        latitude = float(latitude)
        longitude = float(longitude)
    except (TypeError, ValueError):
        return None

    if not (-90 <= latitude <= 90):
        return None

    if not (-180 <= longitude <= 180):
        return None

    try:
        accuracy = float(accuracy) if accuracy is not None else None
    except (TypeError, ValueError):
        accuracy = None

    return {
        "latitude": latitude,
        "longitude": longitude,
        "accuracy": accuracy
    }


def _resolve_location(user_id, latitude, longitude, accuracy):
    """
    Prefer the live position sent by the driver's browser.
    Fall back to the last location saved in the database.
    """

    live = _valid_coordinates(latitude, longitude, accuracy)

    if live:
        return live, "live"

    try:
        saved = get_driver_location(user_id)

        if saved:
            location = _valid_coordinates(
                saved["latitude"],
                saved["longitude"],
                saved["accuracy"]
            )

            if location:
                return location, "saved"

    except Exception:
        logger.exception("Could not read the saved GPS location.")

    return None, None


# ============================================================
# MESSAGE
# ============================================================

def _build_message(driver_name, location, location_source):
    name = str(driver_name or "Driver").strip() or "Driver"
    now = datetime.now().strftime("%d-%m-%Y %I:%M:%S %p")

    message = (
        "SOS EMERGENCY\n\n"
        f"{name} pressed the SOS button and needs help.\n"
        f"Time: {now}\n\n"
        "Please call the driver immediately."
    )

    maps_link = build_maps_link(location)

    if maps_link:
        label = (
            "Live location"
            if location_source == "live"
            else "Last saved location"
        )
        message += f"\n\n{label}:\n{maps_link}"
    else:
        message += "\n\nGPS location is unavailable."

    return message


# ============================================================
# EMAIL FALLBACK
# ============================================================

def _send_sos_email(message_text, driver_name):
    """
    Email fallback using the existing Gmail settings.
    Returns True only when SMTP accepted every recipient.
    """

    try:
        import email_service
    except Exception:
        logger.exception("Email service could not be loaded.")
        return False

    sender = email_service.GMAIL_SENDER
    password = email_service.GMAIL_APP_PASSWORD

    recipients = [
        address
        for address in email_service.EMERGENCY_EMAILS
        if email_service.validate_email(address)
    ]

    if not sender or not password or not recipients:
        logger.warning("Gmail is not configured. SOS email skipped.")
        return False

    message = EmailMessage()
    message["Subject"] = f"SOS EMERGENCY: {driver_name} needs help"
    message["From"] = sender
    message["To"] = ", ".join(recipients)
    message.set_content(message_text)

    try:
        context = ssl.create_default_context()

        with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(sender, password)

            refused = server.send_message(message)

            return not refused

    except Exception:
        logger.exception("SOS email delivery failed.")
        return False


# ============================================================
# SEND SOS
# ============================================================

def send_sos(
    user_id,
    driver_name,
    latitude=None,
    longitude=None,
    accuracy=None
):
    now = time.monotonic()

    with _lock:
        previous = _last_sos.get(user_id)

        if previous is not None and now - previous < COOLDOWN_SECONDS:
            return {
                "success": False,
                "error": "cooldown",
                "retry_after": int(COOLDOWN_SECONDS - (now - previous)) + 1,
                "message": "SOS was already sent a moment ago."
            }

    try:
        contacts = [
            dict(contact)
            for contact in get_linked_emergency_contacts(user_id)
        ]
    except Exception:
        logger.exception("Could not load emergency contacts.")
        return {
            "success": False,
            "error": "database",
            "message": "Could not load emergency contacts."
        }

    location, location_source = _resolve_location(
        user_id,
        latitude,
        longitude,
        accuracy
    )

    message = _build_message(driver_name, location, location_source)

    telegram_ok = 0
    telegram_failed = 0

    chat_ids = [
        contact.get("telegram_chat_id")
        for contact in contacts
        if contact.get("telegram_chat_id")
    ]

    if chat_ids:
        with ThreadPoolExecutor(
            max_workers=min(8, len(chat_ids))
        ) as executor:
            results = list(
                executor.map(
                    lambda chat_id: send_telegram_message(chat_id, message),
                    chat_ids
                )
            )

        telegram_ok = sum(1 for result in results if result)
        telegram_failed = len(results) - telegram_ok

    email_sent = False

    if telegram_ok == 0:
        email_sent = _send_sos_email(message, driver_name)

    success = telegram_ok > 0 or email_sent

    if not chat_ids and not email_sent:
        return {
            "success": False,
            "error": "no_contacts",
            "message": (
                "No linked emergency contacts. Add a contact and link "
                "their Telegram first."
            )
        }

    with _lock:
        _last_sos[user_id] = time.monotonic()

    logger.warning(
        "SOS processed. User: %s, Telegram ok: %s, failed: %s, email: %s",
        user_id,
        telegram_ok,
        telegram_failed,
        email_sent
    )

    return {
        "success": success,
        "telegram_sent": telegram_ok,
        "telegram_failed": telegram_failed,
        "email_sent": email_sent,
        "location_shared": location is not None,
        "location_source": location_source,
        "message": (
            "SOS sent to your emergency contacts."
            if success else
            "SOS could not be delivered. Please call for help directly."
        )
    }