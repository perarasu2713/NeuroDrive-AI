
import logging
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

from email_service import send_emergency_email


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()

TELEGRAM_API = (
    f"https://api.telegram.org/bot{BOT_TOKEN}"
    if BOT_TOKEN else None
)

TELEGRAM_TIMEOUT = 12

logger = logging.getLogger("NotificationService")


# ============================================================
# CONTACT VALUE HELPER
# ============================================================

def get_contact_value(contact, key, default=None):
    """
    Read a value from either a dictionary or sqlite3.Row.
    """

    if contact is None:
        return default

    try:
        return contact[key]
    except (KeyError, IndexError, TypeError):
        return default


# ============================================================
# GOOGLE MAPS LOCATION LINK
# ============================================================

def build_maps_link(location):
    """
    Build a Google Maps link from saved GPS coordinates.
    """

    if not location:
        return None

    try:
        latitude = location.get("latitude")
        longitude = location.get("longitude")

        if latitude is None or longitude is None:
            return None

        latitude = float(latitude)
        longitude = float(longitude)

        if not (-90 <= latitude <= 90):
            return None

        if not (-180 <= longitude <= 180):
            return None

        return (
            "https://www.google.com/maps/search/?api=1"
            f"&query={latitude},{longitude}"
        )

    except (AttributeError, TypeError, ValueError):
        logger.warning("Invalid GPS coordinates. Maps link omitted.")
        return None


# ============================================================
# EMERGENCY MESSAGE
# ============================================================

def build_emergency_message(driver_name, location=None):
    """
    Create the emergency Telegram notification.
    """

    name = str(driver_name or "Driver").strip() or "Driver"

    message = (
        "🚨 DRIVER DROWSINESS EMERGENCY ALERT 🚨\n\n"
        f"Driver: {name}\n"
        "Status: Drowsiness detected\n"
        "Alert: Eyes remained closed for 1 second.\n\n"
        "Please contact the driver immediately."
    )

    maps_link = build_maps_link(location)

    if maps_link:
        message += (
            "\n\n📍 Driver's last saved GPS location:\n"
            f"{maps_link}"
        )
    else:
        message += (
            "\n\n📍 GPS location is currently unavailable."
        )

    return message


# ============================================================
# SEND TELEGRAM MESSAGE
# ============================================================

def send_telegram_message(chat_id, message):
    """
    Send one Telegram message.
    Returns True only when Telegram confirms delivery.
    """

    if not TELEGRAM_API:
        logger.error(
            "Telegram bot token is not configured."
        )
        return False

    if not chat_id:
        return False

    try:
        response = requests.post(
            f"{TELEGRAM_API}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": message
            },
            timeout=TELEGRAM_TIMEOUT
        )

        try:
            result = response.json()
        except ValueError:
            logger.error(
                "Telegram returned an invalid response."
            )
            return False

        if response.ok and result.get("ok") is True:
            return True

        error_code = result.get(
            "error_code",
            response.status_code
        )

        logger.warning(
            "Telegram message delivery failed. Error code: %s",
            error_code
        )

        return False

    except requests.RequestException:
        logger.exception(
            "Telegram message could not be delivered."
        )
        return False


# ============================================================
# GMAIL FALLBACK
# ============================================================

def send_gmail_fallback(driver_name, location=None):
    """
    Send Gmail emergency notification when Telegram delivery
    is unavailable or all Telegram attempts fail.
    """

    try:
        result = send_emergency_email(
            driver_name=driver_name,
            location=location
        )

        if result is True:
            logger.info(
                "Gmail emergency fallback sent successfully."
            )
            return True

        logger.warning(
            "Gmail emergency fallback was not confirmed."
        )

        return False

    except Exception:
        logger.exception(
            "Gmail emergency fallback failed."
        )
        return False


# ============================================================
# SEND EMERGENCY ALERT TO ALL CONTACTS
# ============================================================

def send_drowsiness_alert(
    driver_name,
    contacts,
    location=None
):
    """
    Send Telegram notifications to all linked contacts.

    Gmail fallback is attempted when:
      1. There are no linked Telegram contacts.
      2. Every Telegram delivery attempt fails.

    If at least one Telegram delivery succeeds, Gmail fallback
    is not sent to avoid unnecessary duplicate notifications.

    Returns a list compatible with update_alert_delivery().
    """

    results = []

    message = build_emergency_message(
        driver_name,
        location
    )

    contacts = list(contacts or [])

    # --------------------------------------------------------
    # CASE 1: NO LINKED TELEGRAM CONTACTS
    # --------------------------------------------------------

    if not contacts:

        logger.warning(
            "No linked Telegram emergency contacts found."
        )

        gmail_success = send_gmail_fallback(
            driver_name,
            location
        )

        results.append({
            "channel": "Gmail",
            "success": bool(gmail_success)
        })

        return results

    # --------------------------------------------------------
    # CASE 2: SEND TELEGRAM TO EVERY LINKED CONTACT
    # --------------------------------------------------------

    telegram_success_count = 0

    for contact in contacts:

        chat_id = get_contact_value(
            contact,
            "telegram_chat_id"
        )

        contact_name = get_contact_value(
            contact,
            "name",
            "Emergency Contact"
        )

        if not chat_id:

            logger.warning(
                "A linked contact has no Telegram chat ID."
            )

            results.append({
                "channel": "Telegram",
                "success": False,
                "contact": str(contact_name)
            })

            continue

        success = send_telegram_message(
            chat_id,
            message
        )

        results.append({
            "channel": "Telegram",
            "success": bool(success),
            "contact": str(contact_name)
        })

        if success:
            telegram_success_count += 1

    # --------------------------------------------------------
    # CASE 3: GMAIL FALLBACK IF ALL TELEGRAM ATTEMPTS FAIL
    # --------------------------------------------------------

    if telegram_success_count == 0:

        logger.warning(
            "All Telegram delivery attempts failed. "
            "Trying Gmail fallback."
        )

        gmail_success = send_gmail_fallback(
            driver_name,
            location
        )

        results.append({
            "channel": "Gmail",
            "success": bool(gmail_success)
        })

    else:

        logger.info(
            "Telegram emergency notification delivered to "
            "%s contact(s).",
            telegram_success_count
        )

    return results
