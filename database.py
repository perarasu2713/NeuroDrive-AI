import os
import json
import sqlite3
import secrets
from datetime import datetime, timedelta, timezone

from werkzeug.security import generate_password_hash, check_password_hash


DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "drivers.db")


def get_connection():
    connection = sqlite3.connect(DATABASE, timeout=15)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    connection = get_connection()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                mobile TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS emergency_contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                mobile TEXT NOT NULL,
                relationship TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                telegram_chat_id TEXT,
                telegram_username TEXT,
                telegram_linked INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                UNIQUE(user_id, mobile)
            )
        """)

        # Migrate older emergency_contacts tables safely.
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(emergency_contacts)"
            ).fetchall()
        }

        if "telegram_chat_id" not in columns:
            connection.execute(
                "ALTER TABLE emergency_contacts ADD COLUMN telegram_chat_id TEXT"
            )

        if "telegram_username" not in columns:
            connection.execute(
                "ALTER TABLE emergency_contacts ADD COLUMN telegram_username TEXT"
            )

        if "telegram_linked" not in columns:
            connection.execute("""
                ALTER TABLE emergency_contacts
                ADD COLUMN telegram_linked INTEGER NOT NULL DEFAULT 0
            """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS driver_locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL UNIQUE,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                accuracy REAL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS telegram_link_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token TEXT NOT NULL UNIQUE,
                contact_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                expires_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (contact_id)
                    REFERENCES emergency_contacts(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id)
                    REFERENCES users(id) ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS monitoring_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                driver_name TEXT NOT NULL,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                ended_at TIMESTAMP,
                total_blinks INTEGER DEFAULT 0,
                total_yawns INTEGER DEFAULT 0,
                total_alerts INTEGER DEFAULT 0,
                status TEXT DEFAULT 'ACTIVE',
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS emergency_alert_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER,
                user_id INTEGER NOT NULL,
                driver_name TEXT NOT NULL,
                event_type TEXT NOT NULL,
                latitude REAL,
                longitude REAL,
                accuracy REAL,
                telegram_success INTEGER DEFAULT 0,
                gmail_success INTEGER DEFAULT 0,
                delivery_results TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (session_id)
                    REFERENCES monitoring_sessions(id) ON DELETE SET NULL
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_alert_history_user
            ON emergency_alert_history(user_id, created_at)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_sessions_user
            ON monitoring_sessions(user_id, started_at)
        """)

        connection.commit()

    finally:
        connection.close()


# ============================================================
# USER ACCOUNT FUNCTIONS
# ============================================================

def create_user(name, mobile, password):
    connection = get_connection()

    try:
        password_hash = generate_password_hash(password)

        connection.execute("""
            INSERT INTO users (name, mobile, password_hash)
            VALUES (?, ?, ?)
        """, (name, mobile, password_hash))

        connection.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


def get_user_by_mobile(mobile):
    connection = get_connection()

    try:
        return connection.execute(
            "SELECT * FROM users WHERE mobile = ?",
            (mobile,)
        ).fetchone()

    finally:
        connection.close()


def verify_password(user, password):
    if user is None:
        return False

    return check_password_hash(user["password_hash"], password)


# ============================================================
# EMERGENCY CONTACT FUNCTIONS
# ============================================================

def add_emergency_contact(user_id, name, mobile, relationship):
    connection = get_connection()

    try:
        connection.execute("""
            INSERT INTO emergency_contacts
                (user_id, name, mobile, relationship)
            VALUES (?, ?, ?, ?)
        """, (user_id, name, mobile, relationship))

        connection.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


def get_emergency_contacts(user_id):
    connection = get_connection()

    try:
        return connection.execute("""
            SELECT id, name, mobile, relationship,
                   telegram_chat_id, telegram_username, telegram_linked
            FROM emergency_contacts
            WHERE user_id = ?
            ORDER BY id DESC
        """, (user_id,)).fetchall()

    finally:
        connection.close()


def delete_emergency_contact(contact_id, user_id):
    connection = get_connection()

    try:
        cursor = connection.execute("""
            DELETE FROM emergency_contacts
            WHERE id = ? AND user_id = ?
        """, (contact_id, user_id))

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()


def get_linked_emergency_contacts(user_id):
    connection = get_connection()

    try:
        return connection.execute("""
            SELECT id, name, mobile, relationship,
                   telegram_chat_id, telegram_username
            FROM emergency_contacts
            WHERE user_id = ?
              AND telegram_linked = 1
              AND telegram_chat_id IS NOT NULL
        """, (user_id,)).fetchall()

    finally:
        connection.close()


# ============================================================
# DRIVER LOCATION FUNCTIONS
# ============================================================

def save_driver_location(user_id, latitude, longitude, accuracy):
    connection = get_connection()

    try:
        connection.execute("""
            INSERT INTO driver_locations
                (user_id, latitude, longitude, accuracy, updated_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id) DO UPDATE SET
                latitude = excluded.latitude,
                longitude = excluded.longitude,
                accuracy = excluded.accuracy,
                updated_at = CURRENT_TIMESTAMP
        """, (user_id, latitude, longitude, accuracy))

        connection.commit()
        return True

    finally:
        connection.close()


def get_driver_location(user_id):
    connection = get_connection()

    try:
        return connection.execute("""
            SELECT latitude, longitude, accuracy, updated_at
            FROM driver_locations
            WHERE user_id = ?
        """, (user_id,)).fetchone()

    finally:
        connection.close()


# ============================================================
# TELEGRAM CONTACT LINKING
# ============================================================

def create_telegram_link_token(contact_id, user_id):
    connection = get_connection()

    try:
        contact = connection.execute("""
            SELECT id FROM emergency_contacts
            WHERE id = ? AND user_id = ?
        """, (contact_id, user_id)).fetchone()

        if not contact:
            return None

        token = secrets.token_urlsafe(24)
        expires_at = (
            datetime.now(timezone.utc) + timedelta(minutes=15)
        ).isoformat()

        connection.execute("""
            UPDATE telegram_link_tokens
            SET used = 1
            WHERE contact_id = ? AND used = 0
        """, (contact_id,))

        connection.execute("""
            INSERT INTO telegram_link_tokens
                (token, contact_id, user_id, expires_at)
            VALUES (?, ?, ?, ?)
        """, (token, contact_id, user_id, expires_at))

        connection.commit()
        return token

    finally:
        connection.close()


def link_telegram_contact(token, chat_id, username):
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        link = connection.execute("""
            SELECT * FROM telegram_link_tokens
            WHERE token = ? AND used = 0
        """, (token,)).fetchone()

        if not link:
            connection.rollback()
            return False

        expiry = datetime.fromisoformat(link["expires_at"])

        if datetime.now(timezone.utc) > expiry:
            connection.execute("""
                UPDATE telegram_link_tokens
                SET used = 1
                WHERE token = ?
            """, (token,))
            connection.commit()
            return False

        # Prevent the same Telegram chat from being linked twice.
        connection.execute("""
            UPDATE emergency_contacts
            SET telegram_chat_id = NULL,
                telegram_username = NULL,
                telegram_linked = 0
            WHERE telegram_chat_id = ?
        """, (str(chat_id),))

        cursor = connection.execute("""
            UPDATE emergency_contacts
            SET telegram_chat_id = ?,
                telegram_username = ?,
                telegram_linked = 1
            WHERE id = ? AND user_id = ?
        """, (
            str(chat_id),
            username,
            link["contact_id"],
            link["user_id"]
        ))

        if cursor.rowcount == 0:
            connection.rollback()
            return False

        connection.execute("""
            UPDATE telegram_link_tokens
            SET used = 1
            WHERE token = ?
        """, (token,))

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# ============================================================
# MONITORING SESSION FUNCTIONS
# ============================================================

def start_monitoring_session(user_id, driver_name):
    connection = get_connection()

    try:
        cursor = connection.execute("""
            INSERT INTO monitoring_sessions
                (user_id, driver_name, started_at, status)
            VALUES (?, ?, CURRENT_TIMESTAMP, 'ACTIVE')
        """, (user_id, driver_name))

        connection.commit()
        return cursor.lastrowid

    finally:
        connection.close()



def finish_monitoring_session(
    session_id,
    total_blinks,
    total_yawns,
    total_alerts=None,
    user_id=None
):
    connection = get_connection()

    try:
        if user_id is None:
            cursor = connection.execute("""
                UPDATE monitoring_sessions
                SET ended_at = CURRENT_TIMESTAMP,
                    total_blinks = ?,
                    total_yawns = ?,
                    total_alerts = COALESCE(?, total_alerts),
                    status = 'COMPLETED'
                WHERE id = ?
                  AND status = 'ACTIVE'
            """, (
                total_blinks,
                total_yawns,
                total_alerts,
                session_id
            ))
        else:
            cursor = connection.execute("""
                UPDATE monitoring_sessions
                SET ended_at = CURRENT_TIMESTAMP,
                    total_blinks = ?,
                    total_yawns = ?,
                    total_alerts = COALESCE(?, total_alerts),
                    status = 'COMPLETED'
                WHERE id = ?
                  AND user_id = ?
                  AND status = 'ACTIVE'
            """, (
                total_blinks,
                total_yawns,
                total_alerts,
                session_id,
                user_id
            ))

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()



def save_drowsiness_event(session_id, user_id, driver_name, location=None):
    connection = get_connection()

    try:
        latitude = longitude = accuracy = None

        if location:
            latitude = location.get("latitude")
            longitude = location.get("longitude")
            accuracy = location.get("accuracy")

        cursor = connection.execute("""
            INSERT INTO emergency_alert_history (
                session_id, user_id, driver_name, event_type,
                latitude, longitude, accuracy
            )
            VALUES (?, ?, ?, 'DROWSINESS', ?, ?, ?)
        """, (
            session_id, user_id, driver_name,
            latitude, longitude, accuracy
        ))

        connection.execute("""
            UPDATE monitoring_sessions
            SET total_alerts = total_alerts + 1
            WHERE id = ? AND user_id = ?
        """, (session_id, user_id))

        connection.commit()
        return cursor.lastrowid

    finally:
        connection.close()


def update_alert_delivery(alert_id, results, user_id=None):
    connection = get_connection()

    try:
        results = results or []

        telegram_success = any(
            item.get("channel") == "Telegram" and item.get("success")
            for item in results
        )

        gmail_success = any(
            item.get("channel") == "Gmail" and item.get("success")
            for item in results
        )

        if user_id is None:
            cursor = connection.execute("""
                UPDATE emergency_alert_history
                SET telegram_success = ?,
                    gmail_success = ?,
                    delivery_results = ?
                WHERE id = ?
            """, (
                int(telegram_success),
                int(gmail_success),
                json.dumps(results),
                alert_id
            ))
        else:
            cursor = connection.execute("""
                UPDATE emergency_alert_history
                SET telegram_success = ?,
                    gmail_success = ?,
                    delivery_results = ?
                WHERE id = ? AND user_id = ?
            """, (
                int(telegram_success),
                int(gmail_success),
                json.dumps(results),
                alert_id,
                user_id
            ))

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()


# ============================================================
# HISTORY RETRIEVAL FUNCTIONS
# ============================================================

def get_alert_history(user_id, limit=100, offset=0):
    connection = get_connection()

    try:
        return connection.execute("""
            SELECT *
            FROM emergency_alert_history
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ? OFFSET ?
        """, (user_id, limit, offset)).fetchall()

    finally:
        connection.close()


def get_monitoring_sessions(user_id, limit=100, offset=0):
    connection = get_connection()

    try:
        return connection.execute("""
            SELECT *,
                CASE
                    WHEN ended_at IS NOT NULL
                    THEN CAST(
                        (julianday(ended_at) - julianday(started_at)) * 86400
                        AS INTEGER
                    )
                    ELSE NULL
                END AS duration_seconds
            FROM monitoring_sessions
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ? OFFSET ?
        """, (user_id, limit, offset)).fetchall()

    finally:
        connection.close()


def get_monitoring_session_detail(session_id, user_id):
    connection = get_connection()

    try:
        return connection.execute("""
            SELECT *,
                CASE
                    WHEN ended_at IS NOT NULL
                    THEN CAST(
                        (julianday(ended_at) - julianday(started_at)) * 86400
                        AS INTEGER
                    )
                    ELSE NULL
                END AS duration_seconds
            FROM monitoring_sessions
            WHERE id = ? AND user_id = ?
        """, (session_id, user_id)).fetchone()

    finally:
        connection.close()


def get_session_alerts(session_id, user_id):
    connection = get_connection()

    try:
        return connection.execute("""
            SELECT *
            FROM emergency_alert_history
            WHERE session_id = ? AND user_id = ?
            ORDER BY id DESC
        """, (session_id, user_id)).fetchall()

    finally:
        connection.close()