
import logging
import os
import re
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

from database import link_telegram_contact


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()

if not BOT_TOKEN:
    raise RuntimeError(
        "TELEGRAM_BOT_TOKEN is missing from the .env configuration."
    )

TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"

POLLING_TIMEOUT = 25
REQUEST_TIMEOUT = 35

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger("TelegramLinkBot")


# ============================================================
# TELEGRAM API REQUEST
# ============================================================

def telegram_request(method, payload=None):
    """
    Send a request to the Telegram Bot API.
    Never print the API URL because it contains the bot token.
    """

    url = f"{TELEGRAM_API}/{method}"

    try:
        response = requests.post(
            url,
            json=payload or {},
            timeout=REQUEST_TIMEOUT
        )

        try:
            result = response.json()
        except ValueError:
            logger.error(
                "Telegram returned an invalid response."
            )
            return None

        if not response.ok or not result.get("ok"):
            error_code = result.get("error_code", response.status_code)

            logger.error(
                "Telegram API request failed. Method: %s, Error code: %s",
                method,
                error_code
            )
            return None

        return result.get("result")

    except requests.RequestException:
        logger.exception(
            "Telegram network request failed. Method: %s",
            method
        )
        return None


# ============================================================
# SEND TELEGRAM MESSAGE
# ============================================================

def send_message(chat_id, message):
    result = telegram_request(
        "sendMessage",
        {
            "chat_id": chat_id,
            "text": message
        }
    )

    return result is not None


# ============================================================
# PROCESS /START COMMAND
# ============================================================

def process_update(update):
    """
    Process a Telegram update and link an emergency contact
    using the invitation token.
    """

    message = update.get("message")

    if not message:
        return

    chat = message.get("chat", {})
    sender = message.get("from", {})

    chat_id = chat.get("id")
    chat_type = chat.get("type", "")

    message_text = message.get("text", "").strip()

    if not chat_id or not message_text:
        return

    # Linking is allowed only through a private conversation.
    if chat_type != "private":
        return

    # Accept:
    # /start TOKEN
    # /start@BotName TOKEN
    match = re.match(
        r"^/start(?:@\w+)?(?:\s+(\S+))?$",
        message_text,
        flags=re.IGNORECASE
    )

    if not match:
        return

    token = match.group(1)

    if not token:
        send_message(
            chat_id,
            "Welcome to the Driver Emergency Alert Bot!\n\n"
            "To link your Telegram account, open the invitation "
            "link sent by the driver and press START.\n\n"
            "If you already opened the bot, request a fresh "
            "invitation link from the driver's dashboard."
        )
        return

    username = sender.get("username")

    try:
        linked = link_telegram_contact(
            token=token,
            chat_id=chat_id,
            username=username
        )

    except Exception:
        logger.exception(
            "Database error while linking a Telegram contact."
        )

        send_message(
            chat_id,
            "Sorry, we could not complete the linking process. "
            "Please request a new invitation link and try again."
        )
        return

    if linked:
        logger.info(
            "A Telegram emergency contact was linked successfully."
        )

        send_message(
            chat_id,
            "Your Telegram account has been linked successfully!\n\n"
            "You will now receive emergency notifications "
            "when the driver experiences a drowsiness event."
        )

    else:
        logger.warning(
            "Telegram linking failed. The invitation may be invalid, "
            "expired, or already used."
        )

        send_message(
            chat_id,
            "The invitation link is invalid, expired, or already used.\n\n"
            "Please ask the driver to generate a new Telegram "
            "invitation link from the dashboard."
        )


# ============================================================
# MAIN POLLING LOOP
# ============================================================

def main():
    logger.info("Starting Telegram emergency contact linking bot.")

    offset = None

    # Check whether another application has configured a webhook.
    webhook_info = telegram_request("getWebhookInfo")

    if webhook_info is None:
        logger.error(
            "Could not verify the Telegram bot configuration. "
            "Check the bot token and internet connection."
        )
        return

    if webhook_info.get("url"):
        logger.error(
            "A Telegram webhook is currently configured. "
            "Polling cannot work until that webhook is removed. "
            "Remove it from your bot's webhook configuration, "
            "then restart this program."
        )
        return

    logger.info(
        "Telegram bot is ready and waiting for linking requests."
    )

    while True:

        try:
            payload = {
                "timeout": POLLING_TIMEOUT,
                "allowed_updates": ["message"]
            }

            if offset is not None:
                payload["offset"] = offset

            updates = telegram_request(
                "getUpdates",
                payload
            )

            if updates is None:
                time.sleep(3)
                continue

            for update in updates:

                update_id = update.get("update_id")

                if update_id is not None:
                    offset = update_id + 1

                try:
                    process_update(update)

                except Exception:
                    logger.exception(
                        "An error occurred while processing a Telegram update."
                    )

        except KeyboardInterrupt:
            logger.info("Telegram linking bot stopped.")
            break

        except Exception:
            logger.exception(
                "Unexpected error in the Telegram polling loop."
            )
            time.sleep(3)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    try:
        main()

    except KeyboardInterrupt:
        logger.info("Telegram linking bot shut down.")
