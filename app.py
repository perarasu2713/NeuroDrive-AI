import os
import re
import csv
import math
import io
import threading
import time
import logging
import hmac


from telegram_link_bot import process_update

from urllib.parse import quote

from dotenv import load_dotenv
load_dotenv()

import cv2
import numpy as np

from flask import (
    Flask,
    render_template,
    Response,
    jsonify,
    request,
    session,
    redirect,
    url_for,
    stream_with_context,
    make_response
)
import drowsiness_detector


from database import (
    init_db,
    create_user,
    get_user_by_mobile,
    verify_password,

    add_emergency_contact,
    get_emergency_contacts,
    delete_emergency_contact,
    get_linked_emergency_contacts,

    save_driver_location,
    get_driver_location,

    create_telegram_link_token,

    start_monitoring_session,
    finish_monitoring_session,
    save_drowsiness_event,
    update_alert_delivery,

    get_alert_history,
    get_monitoring_sessions,
    get_monitoring_session_detail,
    get_session_alerts
)


# ============================================================
# FLASK CONFIGURATION
# ============================================================

app = Flask(__name__)

app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "development-only-change-this-secret"
)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

logging.basicConfig(level=logging.INFO)

# ============================================================
# TELEGRAM WEBHOOK
# ============================================================

@app.route("/telegram/webhook", methods=["POST"])
def telegram_webhook():
    expected_secret = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    received_secret = request.headers.get(
        "X-Telegram-Bot-Api-Secret-Token", ""
    )

    if not expected_secret or not hmac.compare_digest(
        received_secret, expected_secret
    ):
        return jsonify({"error": "Unauthorized"}), 403

    update = request.get_json(silent=True)

    if not update:
        return jsonify({"error": "Invalid update"}), 400

    try:
        process_update(update)
        return jsonify({"ok": True}), 200

    except Exception:
        app.logger.exception("Telegram webhook processing failed")
        return jsonify({"error": "Processing failed"}), 500

# Initialize database and apply migrations.
init_db()



# ============================================================
# MONITORING SESSION STATE
# ============================================================

# Every logged-in driver has an independent monitoring session and
# an independent detector state. Nothing here is shared between users.
ACTIVE_SESSIONS = {}      # user_id -> monitoring_session_id
USER_STATES = {}          # user_id -> drowsiness_detector.DetectorState
USER_SOUND_ON = {}        # user_id -> sound preference
LAST_SUMMARY = {}         # user_id -> last finished trip summary
SESSION_LOCK = threading.RLock()

# A session with no camera frame for this long is closed automatically
# (browser tab closed, network lost, phone locked, ...).
SESSION_IDLE_TIMEOUT_SECONDS = 45


def get_active_monitoring_session_id(user_id):
    """
    Returns the active monitoring session ID for a user.
    This helper can also be imported by run_personalized.py.
    """
    with SESSION_LOCK:
        return ACTIVE_SESSIONS.get(user_id)


def record_drowsiness_alert(user_id, driver_name, location=None):
    """
    Saves a drowsiness event against the user's active session.

    Call this from run_personalized.py when a new drowsiness
    event is detected.
    """
    session_id = get_active_monitoring_session_id(user_id)

    if not session_id:
        app.logger.warning(
            "No active monitoring session for user %s",
            user_id
        )
        return None

    return save_drowsiness_event(
        session_id,
        user_id,
        driver_name,
        location
    )


# ============================================================
# USER REGISTRATION
# ============================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        mobile = request.form.get("mobile", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not mobile or not password:
            return render_template(
                "register.html",
                error="All fields are required."
            )

        mobile = re.sub(r"[\s-]", "", mobile)

        if not re.fullmatch(r"\+?[0-9]{10,15}", mobile):
            return render_template(
                "register.html",
                error="Enter a valid mobile number."
            )

        if len(password) < 8:
            return render_template(
                "register.html",
                error="Password must contain at least 8 characters."
            )

        if password != confirm_password:
            return render_template(
                "register.html",
                error="Passwords do not match."
            )

        success = create_user(name, mobile, password)

        if not success:
            return render_template(
                "register.html",
                error="This mobile number is already registered."
            )

        return redirect(url_for("login"))

    return render_template("register.html")


# ============================================================
# USER LOGIN
# ============================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        mobile = request.form.get("mobile", "").strip()
        mobile = re.sub(r"[\s-]", "", mobile)

        password = request.form.get("password", "")

        user = get_user_by_mobile(mobile)

        if user and verify_password(user, password):

            session.clear()

            session["user_id"] = user["id"]
            session["driver_name"] = user["name"]
            session["driver_mobile"] = user["mobile"]

            return redirect(url_for("index"))

        return render_template(
            "login.html",
            error="Invalid mobile number or password."
        )

    return render_template("login.html")


# ============================================================
# LOGOUT
# ============================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# ============================================================
# DASHBOARD
# ============================================================

@app.route("/")
def index():

    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template(
        "index.html",
        driver_name=session.get("driver_name")
    )


# ============================================================
# DASHBOARD STATISTICS
# ============================================================

@app.route("/stats")
def stats():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    with SESSION_LOCK:
        state = USER_STATES.get(session["user_id"])

    if state is None:
        blinks, yawns, closed_for = 0, 0, 0.0
    else:
        blinks = state.total_blinks
        yawns = state.total_yawns
        closed_for = drowsiness_detector.closed_seconds(state)

    status = (
        "DROWSY"
        if closed_for >= drowsiness_detector.DROWSY_STATUS_SECONDS
        else "AWAKE"
    )

    return jsonify({
        "blinks": blinks,
        "yawns": yawns,
        "status": status,
        "driver": session.get("driver_name")
    })


# ============================================================
# BROWSER VOICE ALERT API
# ============================================================

@app.route("/api/monitoring/voice-alert")
def browser_voice_alert():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    user_id = session["user_id"]

    alert_callback = globals().get(
        "get_browser_alert_state"
    )

    if not callable(alert_callback):
        return jsonify({
            "active": False,
            "revision": 0,
            "driver_name": session.get("driver_name", "Driver")
        })

    try:
        alert_state = alert_callback(user_id)

        return jsonify(alert_state)

    except Exception:
        app.logger.exception(
            "Could not retrieve browser voice alert state."
        )

        return jsonify({
            "error": "Could not retrieve voice alert state."
        }), 500


# ============================================================
# SOUND TOGGLE
# ============================================================

@app.route("/toggle_sound", methods=["POST"])
def toggle_sound():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    user_id = session["user_id"]

    with SESSION_LOCK:
        new_value = not USER_SOUND_ON.get(user_id, True)
        USER_SOUND_ON[user_id] = new_value

        state = USER_STATES.get(user_id)

        if state is not None:
            state.sound_on = new_value

    return jsonify({
        "sound": new_value
    })


# ============================================================
# EAR GRAPH DATA
# ============================================================

@app.route("/graph_data")
def graph_data():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    with SESSION_LOCK:
        state = USER_STATES.get(session["user_id"])

    if state is None:
        return jsonify({
            "time": [],
            "ear": []
        })

    samples = list(state.graph)

    times = [sample[0] for sample in samples]
    ears = [sample[1] for sample in samples]

    return jsonify({
        "time": times,
        "ear": ears
    })


# ============================================================
# EMERGENCY CONTACTS - GET
# ============================================================

@app.route("/api/emergency-contacts", methods=["GET"])
def fetch_emergency_contacts():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    contacts = get_emergency_contacts(session["user_id"])

    result = []

    for contact in contacts:

        result.append({
            "id": contact["id"],
            "name": contact["name"],
            "mobile": contact["mobile"],
            "relationship": contact["relationship"],
            "telegram_linked": bool(contact["telegram_linked"]),
            "telegram_username": contact["telegram_username"]
        })

    return jsonify(result)


# ============================================================
# EMERGENCY CONTACTS - ADD
# ============================================================

@app.route("/api/emergency-contacts", methods=["POST"])
def save_emergency_contact():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()
    mobile = str(data.get("mobile", "")).strip()
    relationship = str(data.get("relationship", "")).strip()

    if not name:
        return jsonify({
            "error": "Contact name is required."
        }), 400

    mobile = re.sub(r"[\s-]", "", mobile)

    if not re.fullmatch(r"(?:\+91)?[6-9][0-9]{9}", mobile):
        return jsonify({
            "error": "Enter a valid 10-digit Indian mobile number, optionally with +91."
        }), 400

    success = add_emergency_contact(
        session["user_id"],
        name,
        mobile,
        relationship
    )

    if not success:
        return jsonify({
            "error": "This mobile number is already saved."
        }), 409

    return jsonify({
        "message": "Emergency contact added successfully."
    }), 201


# ============================================================
# EMERGENCY CONTACTS - DELETE
# ============================================================

@app.route(
    "/api/emergency-contacts/<int:contact_id>",
    methods=["DELETE"]
)
def remove_emergency_contact(contact_id):

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    success = delete_emergency_contact(
        contact_id,
        session["user_id"]
    )

    if not success:
        return jsonify({
            "error": "Contact not found."
        }), 404

    return jsonify({
        "message": "Emergency contact deleted successfully."
    })


# ============================================================
# TELEGRAM - GENERATE CONTACT LINK
# ============================================================

@app.route(
    "/api/emergency-contacts/<int:contact_id>/telegram-link",
    methods=["POST"]
)
def generate_telegram_link(contact_id):

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    bot_username = (
        os.getenv("TELEGRAM_BOT_USERNAME", "")
        .strip()
        .lstrip("@")
    )

    if not bot_username:
        return jsonify({
            "error": "TELEGRAM_BOT_USERNAME is missing from your .env file."
        }), 500

    try:
        token = create_telegram_link_token(
            contact_id,
            session["user_id"]
        )

    except Exception:
        app.logger.exception(
            "Could not create Telegram linking token"
        )

        return jsonify({
            "error": "Could not create the Telegram link."
        }), 500

    if not token:
        return jsonify({
            "error": "Contact not found for this account."
        }), 404

    link = f"https://t.me/{bot_username}?start={quote(token)}"

    return jsonify({
        "message": "Telegram invitation link created. It expires in 15 minutes and can be used once.",
        "link": link,
        "expires_in_minutes": 15
    }), 200


# ============================================================
# TELEGRAM - CURRENT LINK STATUS
# ============================================================

@app.route(
    "/api/emergency-contacts/telegram-status",
    methods=["GET"]
)
def telegram_link_status():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    contacts = get_emergency_contacts(session["user_id"])

    result = []

    for contact in contacts:
        result.append({
            "id": contact["id"],
            "name": contact["name"],
            "telegram_linked": bool(contact["telegram_linked"]),
            "telegram_username": contact["telegram_username"]
        })

    return jsonify(result)


# ============================================================
# DRIVER GPS LOCATION - SAVE
# ============================================================

@app.route("/api/location", methods=["POST"])
def save_location():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}

    try:
        latitude = float(data.get("latitude"))
        longitude = float(data.get("longitude"))
        accuracy = float(data.get("accuracy", 0))

    except (TypeError, ValueError):
        return jsonify({
            "error": "Invalid location data."
        }), 400

    if not all(math.isfinite(value) for value in (
        latitude, longitude, accuracy
    )):
        return jsonify({
            "error": "Location values must be finite numbers."
        }), 400

    if not -90 <= latitude <= 90:
        return jsonify({
            "error": "Invalid latitude."
        }), 400

    if not -180 <= longitude <= 180:
        return jsonify({
            "error": "Invalid longitude."
        }), 400

    if not 0 <= accuracy <= 100000:
        return jsonify({
            "error": "Invalid accuracy."
        }), 400

    try:
        save_driver_location(
            session["user_id"],
            latitude,
            longitude,
            accuracy
        )

    except Exception:
        app.logger.exception("Failed to save driver location")

        return jsonify({
            "error": "Unable to save location."
        }), 500

    return jsonify({
        "message": "Location saved successfully.",
        "latitude": latitude,
        "longitude": longitude,
        "accuracy": accuracy
    }), 200


# ============================================================
# DRIVER GPS LOCATION - GET
# ============================================================

@app.route("/api/location", methods=["GET"])
def fetch_location():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    location = get_driver_location(session["user_id"])

    if location is None:
        return jsonify({
            "message": "No location saved yet."
        }), 404

    latitude = location["latitude"]
    longitude = location["longitude"]

    return jsonify({
        "latitude": latitude,
        "longitude": longitude,
        "accuracy": location["accuracy"],
        "updated_at": location["updated_at"],
        "maps_url": (
            f"https://www.google.com/maps?q={latitude},{longitude}"
        )
    }), 200


# ============================================================
# EMERGENCY ALERT HISTORY API
# ============================================================

@app.route("/api/history/alerts", methods=["GET"])
def alert_history_api():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    try:
        limit = int(request.args.get("limit", 100))
        offset = int(request.args.get("offset", 0))

        limit = max(1, min(limit, 500))
        offset = max(0, offset)

    except ValueError:
        return jsonify({
            "error": "Invalid pagination values."
        }), 400

    rows = get_alert_history(
        session["user_id"],
        limit,
        offset
    )

    result = []

    for row in rows:
        item = dict(row)

        latitude = item.get("latitude")
        longitude = item.get("longitude")

        item["maps_url"] = (
            f"https://www.google.com/maps?q={latitude},{longitude}"
            if latitude is not None and longitude is not None
            else None
        )

        item["telegram_success"] = bool(item["telegram_success"])
        item["gmail_success"] = bool(item["gmail_success"])

        result.append(item)

    return jsonify(result)


# ============================================================
# MONITORING SESSION HISTORY API
# ============================================================

@app.route("/api/history/sessions", methods=["GET"])
def session_history_api():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    try:
        limit = int(request.args.get("limit", 100))
        offset = int(request.args.get("offset", 0))

        limit = max(1, min(limit, 500))
        offset = max(0, offset)

    except ValueError:
        return jsonify({
            "error": "Invalid pagination values."
        }), 400

    rows = get_monitoring_sessions(
        session["user_id"],
        limit,
        offset
    )

    return jsonify([
        dict(row) for row in rows
    ])


# ============================================================
# SINGLE MONITORING SESSION DETAILS
# ============================================================

@app.route(
    "/api/history/sessions/<int:session_id>",
    methods=["GET"]
)
def session_detail_api(session_id):

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    user_id = session["user_id"]

    session_data = get_monitoring_session_detail(
        session_id,
        user_id
    )

    if not session_data:
        return jsonify({
            "error": "Monitoring session not found."
        }), 404

    alerts = get_session_alerts(
        session_id,
        user_id
    )

    return jsonify({
        "session": dict(session_data),
        "alerts": [dict(alert) for alert in alerts]
    })


# ============================================================
# CSV EXPORT - EMERGENCY ALERT HISTORY
# ============================================================

@app.route("/api/export/alerts.csv")
def export_alert_history_csv():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    rows = get_alert_history(
        session["user_id"],
        limit=5000,
        offset=0
    )

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Alert ID",
        "Driver",
        "Event Type",
        "Date and Time",
        "Latitude",
        "Longitude",
        "Accuracy",
        "Telegram Success",
        "Gmail Success",
        "Delivery Results"
    ])

    for row in rows:
        writer.writerow([
            row["id"],
            row["driver_name"],
            row["event_type"],
            row["created_at"],
            row["latitude"],
            row["longitude"],
            row["accuracy"],
            row["telegram_success"],
            row["gmail_success"],
            row["delivery_results"]
        ])

    response = make_response(output.getvalue())

    response.headers["Content-Type"] = "text/csv"
    response.headers["Content-Disposition"] = (
        "attachment; filename=emergency_alert_history.csv"
    )

    return response


# ============================================================
# CSV EXPORT - MONITORING SESSION HISTORY
# ============================================================

@app.route("/api/export/sessions.csv")
def export_session_history_csv():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    rows = get_monitoring_sessions(
        session["user_id"],
        limit=5000,
        offset=0
    )

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Session ID",
        "Driver",
        "Started At",
        "Ended At",
        "Duration Seconds",
        "Total Blinks",
        "Total Yawns",
        "Total Alerts",
        "Status"
    ])

    for row in rows:
        writer.writerow([
            row["id"],
            row["driver_name"],
            row["started_at"],
            row["ended_at"],
            row["duration_seconds"],
            row["total_blinks"],
            row["total_yawns"],
            row["total_alerts"],
            row["status"]
        ])

    response = make_response(output.getvalue())

    response.headers["Content-Type"] = "text/csv"
    response.headers["Content-Disposition"] = (
        "attachment; filename=monitoring_session_history.csv"
    )

    return response



# ============================================================
# BROWSER CAMERA MONITORING API
# ============================================================

def cleanup_monitoring_session(user_id, monitoring_session_id):
    """Finish one user's monitoring session and reset that user's alerts."""

    # Claim the session atomically so stop / idle-cleanup cannot both run.
    with SESSION_LOCK:
        if ACTIVE_SESSIONS.get(user_id) != monitoring_session_id:
            return

        ACTIVE_SESSIONS.pop(user_id, None)
        state = USER_STATES.pop(user_id, None)

    total_blinks = state.total_blinks if state else 0
    total_yawns = state.total_yawns if state else 0

    if state is not None:
        try:
            LAST_SUMMARY[user_id] = drowsiness_detector.build_summary(state)
        except Exception:
            app.logger.exception("Could not build trip summary.")

    cleanup_callback = globals().get(
        "reset_personalized_alert_state"
    )

    if callable(cleanup_callback):
        try:
            cleanup_callback(user_id)
        except Exception:
            app.logger.exception(
                "Could not reset personalized alert state."
            )

    try:
        finish_monitoring_session(
            monitoring_session_id,
            total_blinks,
            total_yawns,
            None,
            user_id
        )

        app.logger.info(
            "Monitoring session completed: %s",
            monitoring_session_id
        )

    except Exception:
        app.logger.exception(
            "Could not finish monitoring session."
        )

    # Release this user's face tracker.
    if state is not None:
        state.close()


# ============================================================
# AUTOMATIC CLEANUP OF ABANDONED SESSIONS
# ============================================================

def _idle_session_reaper():
    while True:
        time.sleep(15)

        try:
            now = time.monotonic()
            stale = []

            with SESSION_LOCK:
                for user_id, state in list(USER_STATES.items()):
                    if now - state.last_seen > SESSION_IDLE_TIMEOUT_SECONDS:
                        session_id = ACTIVE_SESSIONS.get(user_id)

                        if session_id:
                            stale.append((user_id, session_id))

            for user_id, session_id in stale:
                app.logger.info(
                    "Closing idle monitoring session %s (user %s).",
                    session_id,
                    user_id
                )
                cleanup_monitoring_session(user_id, session_id)

        except Exception:
            app.logger.exception("Idle session cleanup failed.")


threading.Thread(
    target=_idle_session_reaper,
    name="IdleSessionReaper",
    daemon=True
).start()


# ============================================================
# START MONITORING
# ============================================================

@app.route("/api/monitoring/start", methods=["POST"])
def start_browser_monitoring():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    user_id = session["user_id"]
    driver_name = session.get(
        "driver_name",
        "Unknown Driver"
    )

    LAST_SUMMARY.pop(user_id, None)

    # If this same driver still has an old session (closed tab,
    # second device, refresh), close it and start a fresh one.
    # Other drivers are never affected.
    with SESSION_LOCK:
        previous_session_id = ACTIVE_SESSIONS.get(user_id)

    if previous_session_id:
        cleanup_monitoring_session(user_id, previous_session_id)

    monitoring_session_id = None

    try:
        cleanup_callback = globals().get(
            "reset_personalized_alert_state"
        )

        if callable(cleanup_callback):
            cleanup_callback(user_id)

        monitoring_session_id = start_monitoring_session(
            user_id,
            driver_name
        )

        if not monitoring_session_id:
            return jsonify({
                "error": "Could not start monitoring session."
            }), 500

        with SESSION_LOCK:
            state = drowsiness_detector.create_state(
                user_id=user_id,
                sound_on=USER_SOUND_ON.get(user_id, True)
            )

            USER_STATES[user_id] = state
            ACTIVE_SESSIONS[user_id] = monitoring_session_id

        app.logger.info(
            "Browser monitoring started. User: %s, Session ID: %s",
            user_id,
            monitoring_session_id
        )

        return jsonify({
            "success": True,
            "session_id": monitoring_session_id,
            "message": "Monitoring started successfully."
        })

    except Exception:
        app.logger.exception(
            "Could not start browser monitoring."
        )

        if monitoring_session_id is not None:
            with SESSION_LOCK:
                ACTIVE_SESSIONS.setdefault(user_id, monitoring_session_id)

            cleanup_monitoring_session(
                user_id,
                monitoring_session_id
            )

        return jsonify({
            "error": "Failed to start monitoring."
        }), 500


# ============================================================
# PROCESS BROWSER CAMERA FRAMES
# ============================================================

@app.route("/api/monitoring/frame", methods=["POST"])
def process_browser_frame():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    user_id = session["user_id"]

    with SESSION_LOCK:
        monitoring_session_id = ACTIVE_SESSIONS.get(user_id)
        state = USER_STATES.get(user_id)

    if not monitoring_session_id or state is None:
        return jsonify({
            "error": "No active monitoring session."
        }), 409

    state.touch()

    frame_bytes = request.get_data()

    if not frame_bytes:
        return jsonify({
            "error": "No camera frame received."
        }), 400

    if len(frame_bytes) > 2 * 1024 * 1024:
        return jsonify({
            "error": "Camera frame is too large."
        }), 413

    try:
        image_array = np.frombuffer(
            frame_bytes,
            dtype=np.uint8
        )

        frame = cv2.imdecode(
            image_array,
            cv2.IMREAD_COLOR
        )

        if frame is None:
            return jsonify({
                "error": "Invalid camera frame."
            }), 400

        # Only this user's frames are serialized (inside their own
        # state lock). Other drivers are processed in parallel.
        if get_active_monitoring_session_id(user_id) != monitoring_session_id:
            return jsonify({
                "error": "Monitoring session has ended."
            }), 409

        processed_frame = drowsiness_detector.process_frame(
            frame,
            state
        )

        success, encoded_frame = cv2.imencode(
            ".jpg",
            processed_frame
        )

        if not success:
            return jsonify({
                "error": "Could not encode processed frame."
            }), 500

        return Response(
            encoded_frame.tobytes(),
            mimetype="image/jpeg",
            headers={
                "Cache-Control": "no-store"
            }
        )

    except Exception:
        app.logger.exception(
            "Browser camera frame processing failed."
        )

        return jsonify({
            "error": "Frame processing failed."
        }), 500


# ============================================================
# STOP MONITORING
# ============================================================

@app.route("/api/monitoring/stop", methods=["POST"])
def stop_browser_monitoring():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    user_id = session["user_id"]

    monitoring_session_id = get_active_monitoring_session_id(user_id)

    if not monitoring_session_id:
        return jsonify({
            "success": True,
            "message": "No active monitoring session."
        })

    cleanup_monitoring_session(
        user_id,
        monitoring_session_id
    )

    return jsonify({
        "success": True,
        "message": "Monitoring stopped successfully.",
        "summary": LAST_SUMMARY.get(user_id)
    })


# ============================================================
# FATIGUE INTELLIGENCE API
# ============================================================

@app.route("/api/monitoring/insights", methods=["GET"])
def monitoring_insights():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    user_id = session["user_id"]

    with SESSION_LOCK:
        state = USER_STATES.get(user_id)

    if state is None:
        return jsonify({
            "active": False,
            "summary": LAST_SUMMARY.get(user_id)
        })

    data = drowsiness_detector.compute_insights(state)
    data["active"] = True

    return jsonify(data)


# ============================================================
# ESCALATING TIERS AND INCIDENT LOG
# ============================================================

@app.route("/api/monitoring/tier", methods=["GET"])
def monitoring_tier():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    import tiered_alerts

    with SESSION_LOCK:
        state = USER_STATES.get(session["user_id"])

    if state is None:
        return jsonify({"active": False, "tier": 0})

    return jsonify(tiered_alerts.tier_info(state))


@app.route("/incidents")
def incidents_page():

    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template(
        "incidents.html",
        driver_name=session.get("driver_name")
    )


@app.route("/api/incidents", methods=["GET"])
def list_driver_incidents():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    import json as json_module
    import incident_store

    try:
        limit = int(request.args.get("limit", 50))
    except ValueError:
        limit = 50

    try:
        rows = incident_store.list_incidents(session["user_id"], limit)
    except Exception:
        app.logger.exception("Could not load incidents.")
        return jsonify({"error": "Could not load incidents."}), 500

    incidents = []

    for row in rows:
        try:
            channels = json_module.loads(row["channels"] or "[]")
        except ValueError:
            channels = []

        created = row["created_at"]

        incidents.append({
            "id": row["id"],
            "alert_id": row["alert_id"],
            "session_id": row["session_id"],
            "tier": row["tier"],
            "eyes_closed_seconds": row["eyes_closed_seconds"],
            "latitude": row["latitude"],
            "longitude": row["longitude"],
            "channels": channels,
            "created_at": (
                created.isoformat()
                if hasattr(created, "isoformat") else created
            ),
            "snapshot_url": (
                f"/api/incidents/{row['id']}/snapshot"
                if row["object_name"] else None
            )
        })

    return jsonify(incidents)


@app.route("/api/incidents/<int:incident_id>/snapshot", methods=["GET"])
def incident_snapshot(incident_id):

    if "user_id" not in session:
        return "Unauthorized", 401

    import cloud_storage
    import incident_store

    # Ownership is enforced by the query: a driver can only open
    # snapshots that belong to their own account.
    incident = incident_store.get_incident(
        incident_id,
        session["user_id"]
    )

    if not incident or not incident["object_name"]:
        return "Not found", 404

    image = cloud_storage.download(
        incident["storage_backend"],
        incident["object_name"]
    )

    if not image:
        return "Snapshot unavailable", 404

    return Response(
        image,
        mimetype="image/jpeg",
        headers={"Cache-Control": "private, max-age=300"}
    )


# ============================================================
# SOS EMERGENCY
# ============================================================

@app.route("/api/sos", methods=["POST"])
def send_driver_sos():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    # Imported here so the rest of the app never depends on it.
    import sos_service

    data = request.get_json(silent=True) or {}

    result = sos_service.send_sos(
        session["user_id"],
        session.get("driver_name", "Driver"),
        data.get("latitude"),
        data.get("longitude"),
        data.get("accuracy")
    )

    if result.get("error") == "cooldown":
        status = 429
    elif result.get("error") == "no_contacts":
        status = 400
    elif result.get("error"):
        status = 500
    else:
        status = 200

    return jsonify(result), status


@app.route("/api/monitoring/break-ack", methods=["POST"])
def acknowledge_driver_break():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    with SESSION_LOCK:
        state = USER_STATES.get(session["user_id"])

    if state is None:
        return jsonify({"error": "No active monitoring session."}), 409

    drowsiness_detector.acknowledge_break(state)

    return jsonify({"success": True})


# ============================================================
# APPLICATION SHUTDOWN
# ============================================================

@app.teardown_appcontext
def stop_alarm_on_teardown(error=None):
    # Do not close the shared camera here because Flask may create
    # multiple application contexts while the stream is active.
    pass


# ============================================================
# RUN FLASK APPLICATION
# ============================================================

if __name__ == "__main__":

    app.logger.info("Starting NextGen Drive Monitor...")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        threaded=True,
        use_reloader=False
    )