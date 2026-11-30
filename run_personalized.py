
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
    max_workers=3,
    thread_name_prefix="EmergencyNotification"
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger("NextGenDriveMonitor")

state_lock = threading.RLock()

closed_since = None
alert_active = False

active_user_id = None
active_session_id = None
# Browser-based personalized voice alert state
browser_alert_active = False
browser_alert_revision = 0
browser_alert_driver_name = "Driver"


# ============================================================
# WRAP THE REAL CAMERA PROCESSOR
# ============================================================

# app.py calls drowsiness_detector.process_frame(frame).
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
        logger.exception(
            "Could not retrieve GPS location."
        )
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
        # Get the latest linked Telegram contacts.
        contacts = [
            dict(contact)
            for contact in get_linked_emergency_contacts(user_id)
        ]

        results = send_drowsiness_alert(
            driver_name=driver_name,
            contacts=contacts,
            location=location_data
        )

        update_alert_delivery(
            alert_id,
            results,
            user_id
        )

        logger.info(
            "Notification delivery results saved for alert %s.",
            alert_id
        )

    except Exception:
        logger.exception(
            "Emergency notification processing failed."
        )


# ============================================================
# RESET ALERT STATE
# ============================================================

def reset_personalized_alert_state(user_id=None):
    global closed_since
    global alert_active
    global active_user_id
    global active_session_id
    global browser_alert_active
    global browser_alert_revision
    global browser_alert_driver_name

    with state_lock:

        if (
            user_id is not None
            and active_user_id is not None
            and active_user_id != user_id
        ):
            return

        closed_since = None
        alert_active = False
        active_user_id = None
        active_session_id = None

# Stop any active browser voice warning.
        browser_alert_active = False
        browser_alert_revision += 1
        browser_alert_driver_name = "Driver"

    # Stop both audio systems.
    stop_warning()
    drowsiness_detector.stop_alarm()

    logger.info(
        "Personalized alert state reset."
    )


# ============================================================
# DRAW THE RED ALERT
# ============================================================

def draw_drowsiness_alert(frame):
    if frame is None:
        return frame

    height, width = frame.shape[:2]

    # Red alert banner.
    cv2.rectangle(
        frame,
        (10, 10),
        (width - 10, 75),
        (0, 0, 200),
        -1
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
# PERSONALIZED CAMERA PROCESSOR
# ============================================================

def enhanced_process_frame(frame):
    global closed_since
    global alert_active
    global active_user_id
    global active_session_id
    global browser_alert_active
    global browser_alert_revision
    global browser_alert_driver_name

    # First perform face and eye detection.
    processed_frame = original_process_frame(frame)

    if processed_frame is None:
        return processed_frame

    # The camera generator is wrapped with stream_with_context.
    if not has_request_context():
        return processed_frame

    user_id = session.get("user_id")
    driver_name = session.get("driver_name", "Driver")

    if not user_id:
        return processed_frame

    session_id = existing_app.get_active_monitoring_session_id(
        user_id
    )

    if not session_id:
        return processed_frame

    # Get the detector's current eye state.
    eyes_closed = bool(
        drowsiness_detector.EYE_CLOSED
    )

    current_time = time.monotonic()

    should_trigger = False
    should_stop = False
    show_alert = False
    session_changed = False

    # --------------------------------------------------------
    # UPDATE THE SINGLE ALERT STATE
    # --------------------------------------------------------

    with state_lock:

        # Reset state when a new monitoring session starts.
        if (
            active_session_id != session_id
            or active_user_id != user_id
        ):
            session_changed = alert_active

            closed_since = None
            alert_active = False

            active_user_id = user_id
            active_session_id = session_id

        # ----------------------------------------------------
        # EYES CLOSED
        # ----------------------------------------------------

        if eyes_closed:

            if closed_since is None:
                closed_since = current_time

            closed_duration = current_time - closed_since

            # Trigger only once per continuous closure.
            if (
                closed_duration >= DROWSY_DURATION
                and not alert_active
            ):
                alert_active = True
                should_trigger = True

            show_alert = alert_active

        # ----------------------------------------------------
        # EYES OPEN
        # ----------------------------------------------------

        else:
            closed_since = None

            if alert_active:
                alert_active = False
                should_stop = True

            show_alert = False

    # --------------------------------------------------------
    # STOP OLD SESSION AUDIO IF SESSION CHANGED
    # --------------------------------------------------------

    if session_changed:
     if not BROWSER_VOICE_ALERTS:
        stop_warning()

    drowsiness_detector.stop_alarm()

    # --------------------------------------------------------
    # DRAW ALERT ONLY WHILE EYES REMAIN CLOSED
    # --------------------------------------------------------

    if show_alert:
        processed_frame = draw_drowsiness_alert(
            processed_frame
        )

    # --------------------------------------------------------
    # START A NEW ALERT CYCLE
    # --------------------------------------------------------

    if should_trigger:
            # Notify the browser to start personalized voice alert.
        browser_alert_active = True
        browser_alert_revision += 1
        browser_alert_driver_name = driver_name

        logger.warning(
            "DROWSINESS DETECTED: %s",
            driver_name
        )

        # Start local alarm if enabled.
        if drowsiness_detector.SOUND_ON:
            drowsiness_detector.start_alarm()

        # Start personalized voice warning.
        if not BROWSER_VOICE_ALERTS:
            speak_warning(driver_name)

        # Capture the current saved GPS location.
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
                logger.error(
                    "Drowsiness event could not be saved."
                )

        except Exception:
            logger.exception(
                "Could not save or dispatch the emergency alert."
            )

    # --------------------------------------------------------
    # STOP ALERT IMMEDIATELY WHEN EYES OPEN
    # --------------------------------------------------------

    if should_stop:
        # Notify the browser to stop personalized voice alert.
        browser_alert_active = False
        browser_alert_revision += 1

        # Stop server-side voice only in local voice mode.
        if not BROWSER_VOICE_ALERTS:
            stop_warning()

        drowsiness_detector.stop_alarm()

        logger.info(
            "Eyes opened. Voice and alert stopped."
        )    

        return processed_frame
        # Always return the processed camera frame.
    return processed_frame


# ============================================================
# BROWSER VOICE ALERT API CALLBACK
# ============================================================

def get_browser_alert_state(user_id):
    with state_lock:
        if active_user_id != user_id:
            return {
                "active": False,
                "revision": browser_alert_revision,
                "driver_name": "Driver"
            }

        return {
            "active": browser_alert_active,
            "revision": browser_alert_revision,
            "driver_name": browser_alert_driver_name
        }



# ============================================================
# CONNECT TO THE ACTUAL CAMERA PROCESSOR
# ============================================================

drowsiness_detector.process_frame = enhanced_process_frame

# app.py calls this callback when the camera stream ends.
existing_app.get_browser_alert_state = (
    get_browser_alert_state
)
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

    logger.info(
        "Starting NextGen Drive Monitor."
    )

    existing_app.app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        use_reloader=False,
        threaded=True
    )
