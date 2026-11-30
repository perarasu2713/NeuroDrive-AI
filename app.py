import os
import re
import csv
import math
import io
import threading
import logging

from urllib.parse import quote

from dotenv import load_dotenv
load_dotenv()

import cv2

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

# Initialize database and apply migrations.
init_db()

# Reset detection values when the application starts.
drowsiness_detector.reset_detection_counters()


# ============================================================
# MONITORING SESSION STATE
# ============================================================

ACTIVE_SESSIONS = {}
SESSION_LOCK = threading.Lock()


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

    status = (
        "DROWSY"
        if drowsiness_detector.COUNTER >=
        drowsiness_detector.DROWSY_FRAME_THRESHOLD
        else "AWAKE"
    )

    return jsonify({
        "blinks": drowsiness_detector.TOTAL_BLINKS,
        "yawns": drowsiness_detector.TOTAL_YAWNS,
        "status": status,
        "driver": session.get("driver_name")
    })


# ============================================================
# SOUND TOGGLE
# ============================================================

@app.route("/toggle_sound", methods=["POST"])
def toggle_sound():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    drowsiness_detector.SOUND_ON = (
        not drowsiness_detector.SOUND_ON
    )

    if not drowsiness_detector.SOUND_ON:
        drowsiness_detector.stop_alarm()

    return jsonify({
        "sound": drowsiness_detector.SOUND_ON
    })


# ============================================================
# EAR GRAPH DATA
# ============================================================

@app.route("/graph_data")
def graph_data():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    times = []
    ears = []

    try:
        with open(
            drowsiness_detector.CSV_FILE_PATH,
            "r",
            newline="",
            encoding="utf-8"
        ) as file:

            reader = csv.DictReader(file)

            for row in reader:
                times.append(float(row["Time"]))
                ears.append(float(row["EAR"]))

    except (
        FileNotFoundError,
        KeyError,
        ValueError,
        TypeError
    ):
        return jsonify({
            "time": [],
            "ear": []
        })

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
# CAMERA INITIALIZATION
# ============================================================

cap = cv2.VideoCapture(0)

if cap.isOpened():
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
else:
    app.logger.error("Camera could not be opened.")


# ============================================================
# GENERATE CAMERA FRAMES
# ============================================================


def generate_frames(user_id, driver_name):
    monitoring_session_id = None

    try:
        if not cap.isOpened():
            app.logger.error(
                "Camera is not available."
            )
            return

        # app.py is the single owner of monitoring sessions.
        monitoring_session_id = start_monitoring_session(
            user_id,
            driver_name
        )
        initial_blinks = drowsiness_detector.TOTAL_BLINKS
        initial_yawns = drowsiness_detector.TOTAL_YAWNS

        with SESSION_LOCK:
            ACTIVE_SESSIONS[user_id] = monitoring_session_id

        app.logger.info(
            "Monitoring session started: %s",
            monitoring_session_id
        )

        while True:
            success, frame = cap.read()

            if not success:
                app.logger.error(
                    "Could not read a frame from the camera."
                )
                break

            # run_personalized.py replaces process_frame
            # when the application starts through that file.
            frame = drowsiness_detector.process_frame(frame)

            success, buffer = cv2.imencode(
                ".jpg",
                frame
            )

            if not success:
                continue

            frame_bytes = buffer.tobytes()

            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n"
                + frame_bytes
                + b"\r\n"
            )

    except GeneratorExit:
        app.logger.info(
            "Video stream disconnected."
        )

    except Exception:
        app.logger.exception(
            "Error during camera streaming."
        )

    finally:
        # Stop personalized voice/alarm state before
        # removing the active monitoring session.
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

        if monitoring_session_id is not None:
            try:
                # None preserves the alert count already saved
                # by save_drowsiness_event().
                finish_monitoring_session(
                    monitoring_session_id,
                    drowsiness_detector.TOTAL_BLINKS - initial_blinks,
                    drowsiness_detector.TOTAL_YAWNS - initial_yawns,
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

            with SESSION_LOCK:
                if (
                    ACTIVE_SESSIONS.get(user_id)
                    == monitoring_session_id
                ):
                    ACTIVE_SESSIONS.pop(
                        user_id,
                        None
                    )

        drowsiness_detector.stop_alarm()


# ============================================================
# VIDEO STREAM ROUTE
# ============================================================

@app.route("/video")
def video():

    if "user_id" not in session:
        return "Unauthorized", 401

    user_id = session["user_id"]
    driver_name = session.get("driver_name", "Unknown Driver")

    # Prevent duplicate monitoring sessions for the same user.
    if get_active_monitoring_session_id(user_id):
        return jsonify({
            "error": "A monitoring session is already active."
        }), 409

    return Response(
        stream_with_context(
            generate_frames(user_id, driver_name)
        ),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )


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