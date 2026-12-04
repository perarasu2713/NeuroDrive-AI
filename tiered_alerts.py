"""
Escalating tiered alerts + automated incident snapshot.

  Tier 0  NORMAL         nothing to report
  Tier 1  EARLY_WARNING  early signs: repeated yawns or rising fatigue
                         -> soft visual warning and a gentle chime (browser)
  Tier 2  ALARM          eyes closed for ALARM_SECONDS
                         -> loud alarm (browser)
  Tier 3  CRITICAL       eyes closed for CRITICAL_SECONDS
                         -> snapshot captured, uploaded to cloud storage,
                            logged as an incident, and emergency contacts are
                            notified (Telegram photo, SMS, email)

This module only reads the per-driver detector state. It never changes the
existing detection or the existing 1-second drowsiness alert.
"""

import logging
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import cv2

import cloud_storage
import drowsiness_detector
import escalation_service
import incident_store

from database import get_driver_location


logger = logging.getLogger("TieredAlerts")


# ============================================================
# CONFIGURATION
# ============================================================

def _float_env(name, default):
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return float(default)


ALARM_SECONDS = _float_env("TIER_ALARM_SECONDS", 1.0)
CRITICAL_SECONDS = max(
    ALARM_SECONDS + 0.5,
    _float_env("TIER_CRITICAL_SECONDS", 3.0)
)

EARLY_WARNING_YAWNS = 2

# Contacts are notified at most once per this many seconds per driver.
# Every critical incident is still logged with its snapshot.
NOTIFY_COOLDOWN_SECONDS = 60

TIER_NAMES = ["NORMAL", "EARLY_WARNING", "ALARM", "CRITICAL"]

_incident_pool = ThreadPoolExecutor(
    max_workers=4,
    thread_name_prefix="CriticalIncident"
)

_io_pool = ThreadPoolExecutor(
    max_workers=4,
    thread_name_prefix="IncidentStorage"
)

_notify_lock = threading.Lock()
_last_notify = {}


# ============================================================
# STATE
# ============================================================

def _init_state(state):
    if not hasattr(state, "tier_closed_since"):
        state.tier_closed_since = None
        state.tier_critical_fired = False
        state.last_incident_id = None


def _peek_fatigue(state):
    """
    Read-only fatigue level. Mirrors the dashboard fatigue score without
    changing any detector state.
    """

    with state.lock:
        now = time.monotonic()

        samples = [
            closed
            for stamp, closed in state.closure_samples
            if now - stamp <= drowsiness_detector.PERCLOS_WINDOW_SECONDS
        ]

        yawns = sum(
            1
            for stamp in state.yawn_times
            if now - stamp <= drowsiness_detector.YAWN_WINDOW_SECONDS
        )

    if len(samples) >= drowsiness_detector.PERCLOS_MIN_SAMPLES:
        perclos = sum(1 for closed in samples if closed) * 100.0 / len(samples)
    else:
        perclos = 0.0

    score = min(70.0, perclos * 3.0) + min(30.0, yawns * 10.0)

    if score >= 60:
        level = "HIGH"
    elif score >= 30:
        level = "MODERATE"
    else:
        level = "LOW"

    return level, yawns


# ============================================================
# TIER FOR THE DASHBOARD (read-only)
# ============================================================

def tier_info(state):
    _init_state(state)

    now = time.monotonic()

    closed_for = 0.0

    if state.eye_closed and state.tier_closed_since is not None:
        closed_for = now - state.tier_closed_since

    fatigue_level, recent_yawns = _peek_fatigue(state)

    if closed_for >= CRITICAL_SECONDS:
        tier = 3
    elif closed_for >= ALARM_SECONDS:
        tier = 2
    elif (
        recent_yawns >= EARLY_WARNING_YAWNS
        or fatigue_level in ("MODERATE", "HIGH")
    ):
        tier = 1
    else:
        tier = 0

    return {
        "active": True,
        "tier": tier,
        "tier_name": TIER_NAMES[tier],
        "eyes_closed_seconds": round(closed_for, 1),
        "alarm_seconds": ALARM_SECONDS,
        "critical_seconds": CRITICAL_SECONDS,
        "fatigue_level": fatigue_level,
        "recent_yawns": recent_yawns,
        "critical_fired": bool(state.tier_critical_fired),
        "last_incident_id": state.last_incident_id,
    }


# ============================================================
# PER-FRAME HOOK
# ============================================================

def on_frame(state, user_id, driver_name, session_id, frame):
    """
    Called once per processed camera frame. Starts the critical response
    exactly once per continuous eye closure.
    """

    _init_state(state)

    now = time.monotonic()

    if not state.eye_closed:
        state.tier_closed_since = None
        state.tier_critical_fired = False
        return

    if state.tier_closed_since is None:
        state.tier_closed_since = now

    closed_for = now - state.tier_closed_since

    if closed_for >= CRITICAL_SECONDS and not state.tier_critical_fired:
        state.tier_critical_fired = True

        snapshot = _make_snapshot(frame, driver_name, closed_for)

        logger.warning(
            "CRITICAL drowsiness: user %s, eyes closed %.1fs",
            user_id,
            closed_for
        )

        _incident_pool.submit(
            _handle_critical,
            state,
            user_id,
            driver_name,
            session_id,
            snapshot,
            closed_for
        )


# ============================================================
# SNAPSHOT
# ============================================================

def _make_snapshot(frame, driver_name, closed_for):
    """Return JPEG bytes of the frame, stamped as evidence."""

    if frame is None:
        return None

    try:
        image = frame.copy()
        height = image.shape[0]

        stamp = datetime.now().strftime("%d-%m-%Y %H:%M:%S")

        cv2.rectangle(
            image, (0, height - 34), (image.shape[1], height), (0, 0, 0), -1
        )

        cv2.putText(
            image,
            f"CRITICAL {closed_for:.0f}s | {driver_name} | {stamp}",
            (8, height - 11),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
            cv2.LINE_AA
        )

        ok, buffer = cv2.imencode(
            ".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), 85]
        )

        return buffer.tobytes() if ok else None

    except Exception:
        logger.exception("Could not create the incident snapshot.")
        return None


# ============================================================
# CRITICAL RESPONSE
# ============================================================

def _get_location(user_id):
    try:
        location = get_driver_location(user_id)

        if location and location["latitude"] is not None:
            return {
                "latitude": location["latitude"],
                "longitude": location["longitude"],
                "accuracy": location["accuracy"],
            }

    except Exception:
        logger.exception("Could not read GPS location.")

    return None


def _store_and_log(
    user_id,
    session_id,
    snapshot,
    closed_for,
    location
):
    """Upload the snapshot, then create the incident log entry."""

    backend = None
    object_name = None

    if snapshot:
        name = (
            f"incidents/user-{user_id}/"
            f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-"
            f"{uuid.uuid4().hex[:8]}.jpg"
        )

        backend, object_name = cloud_storage.upload(name, snapshot)

    alert_id = None

    try:
        alert_id = incident_store.find_latest_alert_id(user_id, session_id)
    except Exception:
        logger.exception("Could not link the incident to an alert.")

    return incident_store.create_incident(
        user_id,
        session_id,
        alert_id,
        round(closed_for, 1),
        backend,
        object_name,
        location
    )


def _handle_critical(
    state,
    user_id,
    driver_name,
    session_id,
    snapshot,
    closed_for
):
    location = _get_location(user_id)

    # Store and log in parallel so a slow upload never delays the alert.
    log_future = _io_pool.submit(
        _store_and_log,
        user_id,
        session_id,
        snapshot,
        closed_for,
        location
    )

    incident_id = None

    try:
        incident_id = log_future.result(timeout=8)
        state.last_incident_id = incident_id
    except Exception:
        logger.warning("Incident log is slow; notifying contacts first.")

    now = time.monotonic()

    with _notify_lock:
        previous = _last_notify.get(user_id)
        allowed = previous is None or now - previous >= NOTIFY_COOLDOWN_SECONDS

        if allowed:
            _last_notify[user_id] = now

    if allowed:
        try:
            channels = escalation_service.escalate(
                user_id,
                driver_name,
                closed_for,
                location,
                incident_id,
                snapshot
            )
        except Exception:
            logger.exception("Critical escalation failed.")
            channels = [{"channel": "all", "success": False}]
    else:
        channels = [{
            "channel": "all",
            "success": False,
            "status": "suppressed_cooldown"
        }]

    if incident_id is None:
        try:
            incident_id = log_future.result(timeout=20)
        except Exception:
            logger.exception("Incident could not be logged.")
            return

    state.last_incident_id = incident_id

    try:
        incident_store.update_incident_channels(
            incident_id, user_id, channels
        )
    except Exception:
        logger.exception("Could not save escalation results.")

    logger.warning(
        "Critical incident %s processed for user %s.",
        incident_id,
        user_id
    )