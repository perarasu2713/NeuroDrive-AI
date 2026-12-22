import os
import time
import threading
import warnings
from collections import deque

import cv2
import mediapipe as mp
import pygame
from scipy.spatial import distance as dist

warnings.filterwarnings("ignore")

# ============================================================
# PATHS
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ALARM_FILE = os.path.join(BASE_DIR, "fire-alarm.mp3")

# ============================================================
# SERVER-SIDE SOUND (local single-user mode only)
# In the cloud the alert voice is played by the user's browser.
# ============================================================

SOUND_ON = True
SOUND_READY = False
ALARM_ON = False

try:
    pygame.mixer.init()

    if os.path.exists(ALARM_FILE):
        pygame.mixer.music.load(ALARM_FILE)
        pygame.mixer.music.set_volume(1.0)
        SOUND_READY = True
    else:
        print("WARNING: fire-alarm.mp3 was not found.")

except Exception as error:
    print("WARNING: Audio system could not be initialized:", error)


def start_alarm():
    global ALARM_ON

    if not SOUND_READY:
        return

    try:
        if not pygame.mixer.music.get_busy():
            pygame.mixer.music.play(-1)
        ALARM_ON = True
    except pygame.error as error:
        print("Alarm playback error:", error)


def stop_alarm():
    global ALARM_ON

    ALARM_ON = False

    if not SOUND_READY:
        return

    try:
        pygame.mixer.music.stop()
    except pygame.error:
        pass


# ============================================================
# MEDIAPIPE
# ============================================================

mp_face_mesh = mp.solutions.face_mesh

LEFT_EYE = [33, 160, 158, 133, 153, 144]
RIGHT_EYE = [362, 385, 387, 263, 373, 380]
MOUTH = [13, 14, 78, 308]

# ============================================================
# DETECTION THRESHOLDS
# ============================================================

EAR_THRESHOLD = 0.18
MAR_THRESHOLD = 0.4
YAWN_FRAME_THRESHOLD = 10

# Used by the dashboard /stats endpoint.
DROWSY_FRAME_THRESHOLD = 20

# ------------------------------------------------------------
# SAMPLING-AWARE TIMING
# Every rule below is expressed in seconds, so its meaning does not
# change when the network or the server slows the frame rate down.
# ------------------------------------------------------------

DROWSY_STATUS_SECONDS = 1.0   # continuous closure for the DROWSY status
YAWN_SECONDS = 2.5            # estimated mouth-open time of one yawn
MAX_SAMPLE_HOLD = 2.0         # longest time one sample may stand for
FACE_LOSS_HOLD = 5.0          # keep a closure alive if the face vanishes

# ------------------------------------------------------------
# FATIGUE INTELLIGENCE SETTINGS
# ------------------------------------------------------------

# PERCLOS window: percentage of time the eyes were closed.
PERCLOS_WINDOW_SECONDS = 60
PERCLOS_MIN_SAMPLES = 5
YAWN_WINDOW_SECONDS = 600

# ------------------------------------------------------------
# DRIVER ATTENTION (HEAD POSE) SETTINGS
# The driver's own neutral head position is learned from the
# first frames, then large turns / nods are flagged.
# ------------------------------------------------------------

ATTENTION_CALIBRATION_FRAMES = 12
ATTENTION_YAW_DELTA = 0.20
ATTENTION_PITCH_DELTA = 0.12
DISTRACTION_SECONDS = 2.0

# Face-mesh landmark indices used for head pose.
NOSE_TIP = 1
FACE_LEFT = 234
FACE_RIGHT = 454
FOREHEAD = 10
CHIN = 152

# Break reminder interval (minutes of continuous monitoring).
# Set BREAK_REMINDER_MINUTES=2 in .env to demo it quickly.
try:
    BREAK_REMINDER_MINUTES = float(
        os.getenv("BREAK_REMINDER_MINUTES", "120")
    )
except ValueError:
    BREAK_REMINDER_MINUTES = 120.0


# ============================================================
# PER-USER DETECTOR STATE
# One instance per logged-in driver. Nothing is shared
# between drivers, including the MediaPipe face tracker.
# ============================================================

class DetectorState:

    def __init__(self, user_id=None, sound_on=True):
        self.user_id = user_id
        self.sound_on = sound_on

        self.lock = threading.RLock()
        self.last_seen = time.monotonic()

        self.counter = 0
        self.total_blinks = 0
        self.eye_closed = False

        self.yawn_counter = 0
        self.total_yawns = 0

        # Sampling-aware timing
        self.last_sample_time = None
        self.closed_since = None
        self.face_lost_since = None
        self.mouth_open_from = None
        self.last_mouth_time = None

        self.ear_history = deque(maxlen=100)

        # (timestamp, EAR) samples for the analytics graph
        self.graph = deque(maxlen=3000)

        # Fatigue intelligence
        self.started_at = time.monotonic()
        self.closure_samples = deque()   # (monotonic time, eyes_closed)
        self.yawn_times = deque()        # monotonic times of yawns
        self.alert_count = 0
        self.fatigue_peak = 0
        self.fatigue_sum = 0
        self.fatigue_samples = 0
        self.next_break_minutes = BREAK_REMINDER_MINUTES

        # Driver attention (head pose)
        self.attention = "CALIBRATING"
        self.attn_calibration_count = 0
        self.attn_yaw_sum = 0.0
        self.attn_pitch_sum = 0.0
        self.attn_base_yaw = 0.0
        self.attn_base_pitch = 0.0
        self.attn_last_time = None
        self.look_away_since = None
        self.distracted = False
        self.distraction_events = 0
        self.distracted_seconds = 0.0

        self.face_mesh = mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.6,
            min_tracking_confidence=0.6
        )

    def touch(self):
        self.last_seen = time.monotonic()

    def close(self):
        with self.lock:
            try:
                if self.face_mesh is not None:
                    self.face_mesh.close()
            except Exception:
                pass
            self.face_mesh = None


def create_state(user_id=None, sound_on=True):
    return DetectorState(user_id=user_id, sound_on=sound_on)


# ============================================================
# EAR / MAR
# ============================================================

def eye_aspect_ratio(eye):
    vertical_a = dist.euclidean(eye[1], eye[5])
    vertical_b = dist.euclidean(eye[2], eye[4])
    horizontal = dist.euclidean(eye[0], eye[3])

    if horizontal == 0:
        return 0.0

    return (vertical_a + vertical_b) / (2.0 * horizontal)


def mouth_aspect_ratio(mouth):
    vertical = dist.euclidean(mouth[0], mouth[1])
    horizontal = dist.euclidean(mouth[2], mouth[3])

    if horizontal == 0:
        return 0.0

    return vertical / horizontal


def extract_landmarks(face_landmarks, indices, width, height):
    points = []

    for index in indices:
        # Sub-pixel positions: rounding to whole pixels distorts the
        # ratios badly when an eye is only a few pixels tall.
        x = face_landmarks.landmark[index].x * width
        y = face_landmarks.landmark[index].y * height
        points.append((x, y))

    return points


# ============================================================
# DRIVER ATTENTION (HEAD POSE)
# ============================================================

def update_attention(state, face_landmarks, frame):
    """
    Estimate head turn (yaw) and nod (pitch) from face landmarks and
    flag a distraction when the driver looks away from the road for
    DISTRACTION_SECONDS. Never raises: detection must keep running.
    """

    try:
        landmarks = face_landmarks.landmark

        nose = landmarks[NOSE_TIP]
        left = landmarks[FACE_LEFT]
        right = landmarks[FACE_RIGHT]
        top = landmarks[FOREHEAD]
        chin = landmarks[CHIN]

        face_width = abs(right.x - left.x)
        face_height = abs(chin.y - top.y)

        if face_width < 1e-6 or face_height < 1e-6:
            return

        yaw = (nose.x - (left.x + right.x) / 2.0) / face_width
        pitch = (nose.y - top.y) / (chin.y - top.y)

        now = time.monotonic()

        # Learn this driver's neutral head position first.
        if state.attn_calibration_count < ATTENTION_CALIBRATION_FRAMES:
            state.attn_yaw_sum += yaw
            state.attn_pitch_sum += pitch
            state.attn_calibration_count += 1
            state.attention = "CALIBRATING"

            if state.attn_calibration_count == ATTENTION_CALIBRATION_FRAMES:
                state.attn_base_yaw = (
                    state.attn_yaw_sum / ATTENTION_CALIBRATION_FRAMES
                )
                state.attn_base_pitch = (
                    state.attn_pitch_sum / ATTENTION_CALIBRATION_FRAMES
                )

            return

        away = (
            abs(yaw - state.attn_base_yaw) > ATTENTION_YAW_DELTA
            or abs(pitch - state.attn_base_pitch) > ATTENTION_PITCH_DELTA
        )

        elapsed = 0.0

        if state.attn_last_time is not None:
            elapsed = min(1.0, now - state.attn_last_time)

        state.attn_last_time = now

        if away:
            if state.look_away_since is None:
                state.look_away_since = now

            if now - state.look_away_since >= DISTRACTION_SECONDS:
                if not state.distracted:
                    state.distracted = True
                    state.distraction_events += 1

                state.distracted_seconds += elapsed
                state.attention = "DISTRACTED"

                cv2.putText(
                    frame, "LOOK AT THE ROAD!", (30, 190),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 140, 255), 3
                )
                return

        else:
            state.look_away_since = None
            state.distracted = False

        state.attention = "FOCUSED"

    except Exception:
        # Attention tracking must never interrupt drowsiness detection.
        pass


# ============================================================
# MAIN FRAME PROCESSOR (per-user)
# Detection only. No alert overlay and no automatic alarm.
# ============================================================

def process_frame(frame, state):
    if frame is None:
        return frame

    with state.lock:

        state.touch()

        if state.face_mesh is None:
            return frame

        frame = cv2.flip(frame, 1)

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = state.face_mesh.process(rgb)

        if results.multi_face_landmarks:
            height, width, _ = frame.shape

            cv2.putText(
                frame, "FACE DETECTED", (30, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2
            )

            for face_landmarks in results.multi_face_landmarks:
                left_eye = extract_landmarks(
                    face_landmarks, LEFT_EYE, width, height
                )
                right_eye = extract_landmarks(
                    face_landmarks, RIGHT_EYE, width, height
                )
                mouth = extract_landmarks(
                    face_landmarks, MOUTH, width, height
                )

                ear = (
                    eye_aspect_ratio(left_eye)
                    + eye_aspect_ratio(right_eye)
                ) / 2.0
                mar = mouth_aspect_ratio(mouth)

                update_attention(state, face_landmarks, frame)

                state.ear_history.append(ear)
                state.graph.append((round(time.time(), 2), round(ear, 3)))

                cv2.putText(
                    frame, f"EAR: {ear:.2f}", (30, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2
                )
                cv2.putText(
                    frame, f"Blinks: {state.total_blinks}", (30, 90),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2
                )
                cv2.putText(
                    frame, f"MAR: {mar:.2f}", (30, 120),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 255), 2
                )
                cv2.putText(
                    frame, f"Yawns: {state.total_yawns}", (30, 150),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2
                )

                now = time.monotonic()
                previous = state.last_sample_time
                state.last_sample_time = now
                state.face_lost_since = None

                state.closure_samples.append((now, ear < EAR_THRESHOLD))

                # Blink / eye-closed detection
                if ear < EAR_THRESHOLD:
                    if state.closed_since is None:
                        state.closed_since = now

                    state.eye_closed = True
                    state.counter += 1
                else:
                    if state.eye_closed:
                        state.total_blinks += 1

                    state.eye_closed = False
                    state.closed_since = None
                    state.counter = 0

                # Yawn detection (elapsed time, not a frame count).
                # Each transition is placed midway between the two
                # samples that enclose it.
                if mar > MAR_THRESHOLD:
                    if state.mouth_open_from is None:
                        state.mouth_open_from = (
                            now if previous is None else
                            now - min(now - previous, MAX_SAMPLE_HOLD) / 2.0
                        )

                    state.yawn_counter += 1
                    state.last_mouth_time = now
                else:
                    if state.mouth_open_from is not None:
                        closed_at = state.last_mouth_time + min(
                            now - state.last_mouth_time, MAX_SAMPLE_HOLD
                        ) / 2.0

                        if (
                            state.yawn_counter >= 2
                            and closed_at - state.mouth_open_from
                            >= YAWN_SECONDS
                        ):
                            state.total_yawns += 1
                            state.yawn_times.append(now)

                    state.mouth_open_from = None
                    state.yawn_counter = 0

        else:
            now = time.monotonic()

            if state.face_lost_since is None:
                state.face_lost_since = now

            # A face that vanishes while the eyes are shut may be a head
            # drop. Keep the closure alive for FACE_LOSS_HOLD seconds
            # instead of silently cancelling the alarm.
            if not (
                state.eye_closed
                and now - state.face_lost_since <= FACE_LOSS_HOLD
            ):
                state.counter = 0
                state.eye_closed = False
                state.closed_since = None

            state.yawn_counter = 0
            state.mouth_open_from = None
            state.last_sample_time = None

            state.attn_last_time = None
            state.look_away_since = None
            state.distracted = False

            cv2.putText(
                frame, "NO FACE DETECTED", (30, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2
            )

        return frame


# ============================================================
# FATIGUE INTELLIGENCE
# PERCLOS (eye-closure percentage over a rolling window) is a
# widely used driver-fatigue metric.
# ============================================================

def closed_seconds(state):
    """How long the eyes have been continuously closed."""

    since = state.closed_since

    if not state.eye_closed or since is None:
        return 0.0

    return time.monotonic() - since


def time_weighted_perclos(samples):
    """
    Share of observed time with closed eyes. Each sample stands for the
    time until the next one, capped at MAX_SAMPLE_HOLD, so bursts of
    frames do not outweigh slow periods.
    """

    samples = list(samples)

    if len(samples) < PERCLOS_MIN_SAMPLES:
        return 0.0

    closed = total = 0.0

    for (start, is_closed), (end, _) in zip(samples, samples[1:]):
        hold = min(end - start, MAX_SAMPLE_HOLD)
        total += hold

        if is_closed:
            closed += hold

    return closed * 100.0 / total if total > 0 else 0.0


def compute_insights(state):
    """Live fatigue score, risk level and break status for one driver."""

    with state.lock:
        now = time.monotonic()

        while (
            state.closure_samples
            and now - state.closure_samples[0][0] > PERCLOS_WINDOW_SECONDS
        ):
            state.closure_samples.popleft()

        while (
            state.yawn_times
            and now - state.yawn_times[0] > YAWN_WINDOW_SECONDS
        ):
            state.yawn_times.popleft()

        perclos = time_weighted_perclos(state.closure_samples)

        recent_yawns = len(state.yawn_times)

        score = min(70.0, perclos * 3.0) + min(30.0, recent_yawns * 10.0)
        score = int(round(min(100.0, score)))

        if score >= 60:
            level = "HIGH"
        elif score >= 30:
            level = "MODERATE"
        else:
            level = "LOW"

        state.fatigue_peak = max(state.fatigue_peak, score)
        state.fatigue_sum += score
        state.fatigue_samples += 1

        drive_minutes = (now - state.started_at) / 60.0

        return {
            "fatigue_score": score,
            "fatigue_level": level,
            "perclos": round(perclos, 1),
            "recent_yawns": recent_yawns,
            "drive_minutes": round(drive_minutes, 1),
            "break_due": drive_minutes >= state.next_break_minutes,
            "break_interval_minutes": BREAK_REMINDER_MINUTES,
            "alerts": state.alert_count,
            "blinks": state.total_blinks,
            "yawns": state.total_yawns,
            "attention": state.attention,
            "distraction_events": state.distraction_events,
            "distracted_seconds": int(state.distracted_seconds),
        }


def acknowledge_break(state):
    with state.lock:
        drive_minutes = (time.monotonic() - state.started_at) / 60.0
        state.next_break_minutes = drive_minutes + BREAK_REMINDER_MINUTES


def build_summary(state):
    """Trip safety summary for one finished monitoring session."""

    with state.lock:
        duration_seconds = int(time.monotonic() - state.started_at)

        peak = state.fatigue_peak
        average = (
            round(state.fatigue_sum / state.fatigue_samples)
            if state.fatigue_samples else 0
        )

        score = 100
        score -= state.alert_count * 10
        score -= int(round(peak / 5.0))
        score -= state.total_yawns * 2
        score -= min(15, state.distraction_events * 3)
        score = max(0, min(100, score))

        if score >= 90:
            rating = "EXCELLENT"
        elif score >= 75:
            rating = "GOOD"
        elif score >= 50:
            rating = "FAIR"
        else:
            rating = "POOR"

        return {
            "duration_seconds": duration_seconds,
            "blinks": state.total_blinks,
            "yawns": state.total_yawns,
            "alerts": state.alert_count,
            "peak_fatigue": peak,
            "average_fatigue": average,
            "distraction_events": state.distraction_events,
            "distracted_seconds": int(state.distracted_seconds),
            "safety_score": score,
            "rating": rating,
        }


# ============================================================
# CLEANUP
# ============================================================

def close_detector():
    try:
        stop_alarm()
    except Exception:
        pass

    try:
        if SOUND_READY:
            pygame.mixer.quit()
    except Exception:
        pass