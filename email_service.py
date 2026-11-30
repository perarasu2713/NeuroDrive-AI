
import os
import ssl
import smtplib

from datetime import datetime
from email.message import EmailMessage
from email.utils import parseaddr
from dotenv import load_dotenv


# ============================================================
# ENVIRONMENT CONFIGURATION
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")

load_dotenv(ENV_PATH)

GMAIL_SENDER = os.getenv("GMAIL_SENDER", "").strip()

GMAIL_APP_PASSWORD = os.getenv(
    "GMAIL_APP_PASSWORD", ""
).replace(" ", "").strip()

EMERGENCY_EMAILS = [
    email.strip()
    for email in os.getenv("EMERGENCY_EMAILS", "").split(",")
    if email.strip()
]


# ============================================================
# EMAIL VALIDATION
# ============================================================

def validate_email(email):
    if not isinstance(email, str):
        return False

    email = email.strip()

    if not email or len(email) > 254:
        return False

    parsed_name, parsed_email = parseaddr(email)

    return (
        parsed_email == email
        and "@" in email
        and "." in email.rsplit("@", 1)[-1]
        and " " not in email
    )


# ============================================================
# SEND EMERGENCY EMAIL
# ============================================================

def send_emergency_email(
    recipients=None,
    driver_name="Driver",
    location=None,
    event_time=None
):
    """
    Send an emergency notification through Gmail SMTP.

    Returns:
        True  = All recipients accepted by SMTP.
        False = Sending failed or one or more recipients rejected.
    """

    if not GMAIL_SENDER or not GMAIL_APP_PASSWORD:
        print("ERROR: Gmail credentials are missing from .env")
        return False

    if not validate_email(GMAIL_SENDER):
        print("ERROR: Invalid Gmail sender address.")
        return False

    if recipients is None:
        recipients = EMERGENCY_EMAILS

    if isinstance(recipients, str):
        recipients = recipients.split(",")

    valid_recipients = []

    for email in recipients:
        if isinstance(email, str):
            email = email.strip()

            if validate_email(email):
                valid_recipients.append(email)

    # Remove duplicate addresses
    recipients = list(dict.fromkeys(valid_recipients))

    if not recipients:
        print("ERROR: No valid emergency email recipients configured.")
        return False

    if event_time is None:
        event_time = datetime.now().strftime(
            "%d-%m-%Y %I:%M:%S %p"
        )

    # --------------------------------------------------------
    # GOOGLE MAPS LOCATION
    # --------------------------------------------------------

    maps_link = "Location unavailable"

    if location:
        try:
            latitude = location.get("latitude")
            longitude = location.get("longitude")

            if latitude is not None and longitude is not None:
                maps_link = (
                    "https://www.google.com/maps?q="
                    f"{latitude},{longitude}"
                )

        except (AttributeError, TypeError):
            pass

    # --------------------------------------------------------
    # EMAIL CONTENT
    # --------------------------------------------------------

    message = EmailMessage()

    message["Subject"] = (
        "URGENT: Driver Drowsiness Alert - NextGen Drive Monitor"
    )

    message["From"] = GMAIL_SENDER
    message["To"] = ", ".join(recipients)

    message.set_content(f"""
NEXTGEN DRIVE MONITOR
EMERGENCY NOTIFICATION

A drowsiness event has been detected.

Driver Name: {driver_name}

Alert Status: DROWSINESS DETECTED

Event Time: {event_time}

Driver Location:
{maps_link}

Please contact the driver immediately.

This is an automated emergency notification
from NextGen Drive Monitor.

Please do not reply to this email.
""")

    # --------------------------------------------------------
    # GMAIL SMTP DELIVERY
    # --------------------------------------------------------

    try:
        print("Connecting to Gmail SMTP...")

        context = ssl.create_default_context()

        with smtplib.SMTP(
            "smtp.gmail.com",
            587,
            timeout=30
        ) as server:

            server.ehlo()

            server.starttls(context=context)

            server.ehlo()

            print("Secure TLS connection established.")
            print("Authenticating Gmail account...")

            server.login(
                GMAIL_SENDER,
                GMAIL_APP_PASSWORD
            )

            print("Gmail authentication successful.")
            print("Sending emergency notification...")

            refused = server.send_message(message)

            if refused:
                print(
                    "WARNING: Some email recipients were rejected."
                )
                return False

        print("Emergency email sent successfully.")
        return True

    except smtplib.SMTPAuthenticationError:
        print("ERROR: Gmail authentication failed.")
        print("Check your Gmail address and App Password.")

    except smtplib.SMTPRecipientsRefused:
        print("ERROR: Gmail rejected all recipient addresses.")

    except smtplib.SMTPServerDisconnected:
        print("ERROR: Gmail disconnected the SMTP connection.")

    except smtplib.SMTPException as error:
        print("SMTP ERROR:", error)

    except ssl.SSLError:
        print("ERROR: Secure TLS connection failed.")

    except OSError as error:
        print("NETWORK ERROR:", error)

    except Exception as error:
        print("UNEXPECTED EMAIL ERROR:", error)

    return False


# ============================================================
# STANDALONE EMAIL TEST
# ============================================================

if __name__ == "__main__":

    print("\nTesting NextGen Drive Monitor Gmail service...")
    print("----------------------------------------------")

    success = send_emergency_email(
        driver_name="Test Driver",
        location=None
    )

    print("----------------------------------------------")

    if success:
        print("GMAIL TEST SUCCESSFUL")
        print("Check the configured emergency email inboxes.")

    else:
        print("GMAIL TEST FAILED")
        print("Check the error message above.")
