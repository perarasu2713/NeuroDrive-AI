
import os
import sys
import subprocess
import threading
import logging


# ============================================================
# CONFIGURATION
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger("VoiceAlert")

voice_lock = threading.RLock()

voice_process = None
alert_active = False


# ============================================================
# STOP CURRENT VOICE PROCESS
# ============================================================

def _stop_voice_process_locked():
    """
    Stop the current speech process immediately.
    Must be called while voice_lock is held.
    """

    global voice_process

    process = voice_process
    voice_process = None

    if process is None:
        return

    try:
        if process.poll() is None:

            process.terminate()

            try:
                process.wait(timeout=0.5)

            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=0.5)

    except Exception:
        logger.exception(
            "Could not stop the voice process."
        )

        try:
            process.kill()
        except Exception:
            pass


# ============================================================
# START PERSONALIZED VOICE WARNING
# ============================================================

def speak_warning(driver_name="Driver"):
    """
    Speak a personalized warning.

    If another warning is already running, stop it first.
    """

    global voice_process
    global alert_active

    name = str(driver_name or "Driver").strip()

    if not name:
        name = "Driver"

    message = (
        f"Warning! {name}, you are feeling drowsy. "
        "Please open your eyes and stay alert."
    )

    # This code runs in a separate Python process.
    # Its termination immediately interrupts the speech.
    child_code = """
import sys
import pyttsx3

message = sys.argv[1]

engine = pyttsx3.init()
engine.setProperty("rate", 165)
engine.setProperty("volume", 1.0)

engine.say(message)
engine.runAndWait()
"""

    with voice_lock:

        # Stop any previous voice before starting a new one.
        _stop_voice_process_locked()

        alert_active = True

        try:

            command = [
                sys.executable,
                "-c",
                child_code,
                message
            ]

            process_options = {
                "stdin": subprocess.DEVNULL,
                "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL
            }

            # Prevent an extra console window on Windows.
            if os.name == "nt":
                process_options["creationflags"] = (
                    subprocess.CREATE_NO_WINDOW
                )

            voice_process = subprocess.Popen(
                command,
                **process_options
            )

            logger.info(
                "Personalized voice warning started."
            )

        except Exception:

            voice_process = None
            alert_active = False

            logger.exception(
                "Could not start personalized voice warning."
            )


# ============================================================
# STOP PERSONALIZED VOICE WARNING
# ============================================================

def stop_warning():
    """
    Stop speech immediately.

    Called when the driver's eyes open.
    """

    global alert_active

    with voice_lock:

        alert_active = False

        _stop_voice_process_locked()

        logger.info(
            "Personalized voice warning stopped."
        )


# ============================================================
# STATUS
# ============================================================

def is_warning_active():
    """
    Check whether the voice process is currently running.
    """

    with voice_lock:

        if not alert_active:
            return False

        if voice_process is None:
            return False

        return voice_process.poll() is None
