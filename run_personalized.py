import logging
import threading
import time
import os
from concurrent.futures import ThreadPoolExecutor

import cv2
from flask import has_request_context, session

import app as existing_app
import drowsiness_detector

from database import (
    get_linked_emergency_contacts,
    get_driver_location,
    save_drowsiness_event,
    update_alert_delivery
)

from voice_alert import speak_warning, stop_warning
from notification_service import send_drowsiness_alert
import tiered_alerts


# ============================================================
# CONFIGURATION
# ============================================================

DROWSY_DURATION = 1.0

# Use browser speech in cloud deployments.
BROWSER_VOICE_ALERTS = (
    os.getenv("BROWSER_VOICE_ALERTS", "false").lower() == "true"
)

# Keep this at 20 for the dashboard /stats endpoint.
# The actual personalized alert uses DROWSY_DURATION.
drowsiness_detector.DROWSY_FRAME_THRESHOLD = 20

notification_executor = ThreadPoolExecutor(
    max_workers=6,
    thread_name_prefix="EmergencyNotification"
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger("NextGenDriveMonitor")


# ============================================================
# PER-USER ALERT STATE
# Every logged-in driver has an independent entry.
# ============================================================

state_lock = threading.RLock()

USER_ALERTS = {}


def _new_alert_entry():
    return {
        "closed_since": None,
        "alert_active": False,
        "session_id": None,
        "browser_alert_active": False,
        "browser_alert_revision": 0,
        "browser_alert_driver_name": "Driver",
    }


def _get_entry(user_id):
    # Caller must hold state_lock.
    entry = USER_ALERTS.get(user_id)

    if entry is None:
        entry = _new_alert_entry()
        USER_ALERTS[user_id] = entry

    return entry


# ============================================================
# WRAP THE REAL CAMERA PROCESSOR
# ============================================================

# app.py calls drowsiness_detector.process_frame(frame, state).
original_process_frame = drowsiness_detector.process_frame


# ============================================================
# LOCATION
# ============================================================

def get_location_data(user_id):
    try:
        location = get_driver_location(user_id)

        if not location:
            logger.warning(
                "GPS location is not available for user %s.",
                user_id
            )
            return None

        latitude = location["latitude"]
        longitude = location["longitude"]
        accuracy = location["accuracy"]

        if latitude is None or longitude is None:
            return None

        return {
            "latitude": latitude,
            "longitude": longitude,
            "accuracy": accuracy
        }

    except Exception:
        logger.exception("Could not retrieve GPS location.")
        return None


# ============================================================
# EMERGENCY NOTIFICATIONS
# ============================================================

def send_emergency_notifications(
    user_id,
    driver_name,
    alert_id,
    location_data
):
    try:
        contacts = [
            dict(contact)
            for contact in get_linked_emergency_contacts(user_id)
        ]

        results = send_drowsiness_alert(
            driver_name=driver_name,
            contacts=contacts,
            location=location_data
        )

        update_alert_delivery(alert_id, results, user_id)

        logger.info(
            "Notification delivery results saved for alert %s.",
            alert_id
        )

    except Exception:
        logger.exception("Emergency notification processing failed.")


# ============================================================
# RESET ALERT STATE (one user, or all users if user_id is None)
# ============================================================

def reset_personalized_alert_state(user_id=None):

    with state_lock:

        if user_id is None:
            entries = list(USER_ALERTS.values())
        else:
            entries = [_get_entry(user_id)]

        for entry in entries:
            entry["closed_since"] = None
            entry["alert_active"] = False
            entry["session_id"] = None

            # Stop any active browser voice warning.
            entry["browser_alert_active"] = False
            entry["browser_alert_revision"] += 1
            entry["browser_alert_driver_name"] = "Driver"

    # Server-side audio exists only in local (non-browser) mode.
    if not BROWSER_VOICE_ALERTS:
        stop_warning()
        drowsiness_detector.stop_alarm()

    logger.info(
        "Personalized alert state reset (user: %s).",
        user_id
    )


# ============================================================
# DRAW THE RED ALERT
# ============================================================

def draw_drowsiness_alert(frame):
    if frame is None:
        return frame

    height, width = frame.shape[:2]

    cv2.rectangle(
        frame, (10, 10), (width - 10, 75), (0, 0, 200), -1
    )

    cv2.putText(
        frame,
        "DROWSINESS ALERT!",
        (30, 55),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.0,
        (255, 255, 255),
        3,
        cv2.LINE_AA
    )

    return frame


# ============================================================
# PERSONALIZED CAMERA PROCESSOR (per user)
# ============================================================

def enhanced_process_frame(frame, state=None):

    # First perform face and eye detection for THIS user's state.
    processed_frame = original_process_frame(frame, state)

    if processed_frame is None or state is None:
        return processed_frame

    if not has_request_context():
        return processed_frame

    user_id = session.get("user_id")
    driver_name = session.get("driver_name", "Driver")

    if not user_id:
        return processed_frame

    session_id = existing_app.get_active_monitoring_session_id(user_id)

    if not session_id:
        return processed_frame

    eyes_closed = bool(state.eye_closed)
    current_time = time.monotonic()

    should_trigger = False
    should_stop = False
    show_alert = False

    # --------------------------------------------------------
    # UPDATE THIS USER'S ALERT STATE
    # --------------------------------------------------------

    with state_lock:

        entry = _get_entry(user_id)

        # New monitoring session for this user: start clean.
        if entry["session_id"] != session_id:
            entry["closed_since"] = None
            entry["alert_active"] = False
            entry["session_id"] = session_id

        if eyes_closed:

            if entry["closed_since"] is None:
                entry["closed_since"] = current_time

            closed_duration = current_time - entry["closed_since"]

            if (
                closed_duration >= DROWSY_DURATION
                and not entry["alert_active"]
            ):
                entry["alert_active"] = True
                should_trigger = True

                entry["browser_alert_active"] = True
                entry["browser_alert_revision"] += 1
                entry["browser_alert_driver_name"] = driver_name

            show_alert = entry["alert_active"]

        else:
            entry["closed_since"] = None

            if entry["alert_active"]:
                entry["alert_active"] = False
                should_stop = True

                entry["browser_alert_active"] = False
                entry["browser_alert_revision"] += 1

            show_alert = False

    # --------------------------------------------------------
    # DRAW ALERT ONLY WHILE EYES REMAIN CLOSED
    # --------------------------------------------------------

    if show_alert:
        processed_frame = draw_drowsiness_alert(processed_frame)

    # --------------------------------------------------------
    # START A NEW ALERT CYCLE
    # --------------------------------------------------------

    if should_trigger:

        logger.warning("DROWSINESS DETECTED: %s", driver_name)

        state.alert_count += 1

        # Server speakers/alarm exist only in local mode.
        if not BROWSER_VOICE_ALERTS:
            if state.sound_on:
                drowsiness_detector.start_alarm()

            speak_warning(driver_name)

        location_data = get_location_data(user_id)

        try:
            alert_id = save_drowsiness_event(
                session_id,
                user_id,
                driver_name,
                location_data
            )

            if alert_id:
                notification_executor.submit(
                    send_emergency_notifications,
                    user_id,
                    driver_name,
                    alert_id,
                    location_data
                )

                logger.info(
                    "Emergency notification queued. Alert ID: %s",
                    alert_id
                )
            else:
                logger.error("Drowsiness event could not be saved.")

        except Exception:
            logger.exception(
                "Could not save or dispatch the emergency alert."
            )

    # --------------------------------------------------------
    # STOP ALERT IMMEDIATELY WHEN EYES OPEN
    # --------------------------------------------------------

    if should_stop:

        if not BROWSER_VOICE_ALERTS:
            stop_warning()
            drowsiness_detector.stop_alarm()

        logger.info("Eyes opened. Voice and alert stopped.")

    # Escalating tiers: critical snapshot, incident log and escalation.
    # Guarded so it can never interrupt the existing detection or alerts.
    try:
        tiered_alerts.on_frame(
            state,
            user_id,
            driver_name,
            session_id,
            processed_frame
        )
    except Exception:
        logger.exception("Tiered alert processing failed.")

    return processed_frame


# ============================================================
# BROWSER VOICE ALERT API CALLBACK (per user)
# ============================================================

def get_browser_alert_state(user_id):
    with state_lock:
        entry = USER_ALERTS.get(user_id)

        if entry is None:
            return {
                "active": False,
                "revision": 0,
                "driver_name": "Driver"
            }

        return {
            "active": entry["browser_alert_active"],
            "revision": entry["browser_alert_revision"],
            "driver_name": entry["browser_alert_driver_name"]
        }


# ============================================================
# CONNECT TO THE ACTUAL CAMERA PROCESSOR
# ============================================================

drowsiness_detector.process_frame = enhanced_process_frame

existing_app.get_browser_alert_state = get_browser_alert_state
existing_app.reset_personalized_alert_state = (
    reset_personalized_alert_state
)


# ============================================================
# GUNICORN APPLICATION ENTRY POINT
# ============================================================

app = existing_app.app


# ============================================================
# START APPLICATION
# ============================================================

if __name__ == "__main__":

    logger.info("Starting NextGen Drive Monitor.")

    existing_app.app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        use_reloader=False,
        threaded=True
    )