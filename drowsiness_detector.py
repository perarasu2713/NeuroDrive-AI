
import os
import csv
import time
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
CSV_FILE_PATH = os.path.join(BASE_DIR, "session_data.csv")

# ============================================================
# SOUND
# The controller calls start_alarm() and stop_alarm().
# This file does not start the alarm automatically.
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

    if not SOUND_ON or not SOUND_READY:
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
# MEDIAPIPE FACE MESH
# ============================================================

mp_face_mesh = mp.solutions.face_mesh

face_mesh = mp_face_mesh.FaceMesh(
    static_image_mode=False,
    max_num_faces=1,
    refine_landmarks=True,
    min_detection_confidence=0.6,
    min_tracking_confidence=0.6
)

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
# The personalized controller independently uses 1 second.
DROWSY_FRAME_THRESHOLD = 20

# ============================================================
# DETECTION STATE
# ============================================================

COUNTER = 0
TOTAL_BLINKS = 0
EYE_CLOSED = False

YAWN_COUNTER = 0
TOTAL_YAWNS = 0

ear_history = deque(maxlen=100)

# ============================================================
# CSV INITIALIZATION
# ============================================================

csv_file = open(
    CSV_FILE_PATH,
    mode="a",
    newline="",
    encoding="utf-8"
)

csv_writer = csv.writer(csv_file)

if os.path.getsize(CSV_FILE_PATH) == 0:
    csv_writer.writerow([
        "Time",
        "EAR",
        "MAR",
        "Blinks",
        "Yawns",
        "Drowsy"
    ])

csv_file.flush()

# ============================================================
# EAR CALCULATION
# ============================================================

def eye_aspect_ratio(eye):
    vertical_a = dist.euclidean(eye[1], eye[5])
    vertical_b = dist.euclidean(eye[2], eye[4])
    horizontal = dist.euclidean(eye[0], eye[3])

    if horizontal == 0:
        return 0.0

    return (
        vertical_a + vertical_b
    ) / (2.0 * horizontal)


# ============================================================
# MAR CALCULATION
# ============================================================

def mouth_aspect_ratio(mouth):
    vertical = dist.euclidean(mouth[0], mouth[1])
    horizontal = dist.euclidean(mouth[2], mouth[3])

    if horizontal == 0:
        return 0.0

    return vertical / horizontal


# ============================================================
# LANDMARK EXTRACTION
# ============================================================

def extract_landmarks(face_landmarks, indices, width, height):
    points = []

    for index in indices:
        x = int(face_landmarks.landmark[index].x * width)
        y = int(face_landmarks.landmark[index].y * height)
        points.append((x, y))

    return points


# ============================================================
# MAIN FRAME PROCESSOR
# Detection only. No alert overlay and no automatic alarm.
# ============================================================

def process_frame(frame):
    global COUNTER
    global TOTAL_BLINKS
    global EYE_CLOSED
    global YAWN_COUNTER
    global TOTAL_YAWNS

    if frame is None:
        return frame

    frame = cv2.flip(frame, 1)

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = face_mesh.process(rgb)

    if results.multi_face_landmarks:
        height, width, _ = frame.shape

        cv2.putText(
            frame,
            "FACE DETECTED",
            (30, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 0),
            2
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

            left_ear = eye_aspect_ratio(left_eye)
            right_ear = eye_aspect_ratio(right_eye)

            ear = (left_ear + right_ear) / 2.0
            mar = mouth_aspect_ratio(mouth)

            ear_history.append(ear)

            # -----------------------------------------------
            # DISPLAY LIVE VALUES
            # -----------------------------------------------

            cv2.putText(
                frame,
                f"EAR: {ear:.2f}",
                (30, 60),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 255, 0),
                2
            )

            cv2.putText(
                frame,
                f"Blinks: {TOTAL_BLINKS}",
                (30, 90),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 255),
                2
            )

            cv2.putText(
                frame,
                f"MAR: {mar:.2f}",
                (30, 120),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 0, 255),
                2
            )

            cv2.putText(
                frame,
                f"Yawns: {TOTAL_YAWNS}",
                (30, 150),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 200, 255),
                2
            )

            # -----------------------------------------------
            # EYE / BLINK DETECTION
            # -----------------------------------------------

            if ear < EAR_THRESHOLD:
                if not EYE_CLOSED:
                    EYE_CLOSED = True
            else:
                if EYE_CLOSED:
                    TOTAL_BLINKS += 1

                EYE_CLOSED = False

            # -----------------------------------------------
            # CONTINUOUS EYE-CLOSURE FRAME COUNTER
            # -----------------------------------------------

            if ear < EAR_THRESHOLD:
                COUNTER += 1
            else:
                COUNTER = 0

            # -----------------------------------------------
            # DASHBOARD DROWSY STATUS
            # -----------------------------------------------

            drowsy_status = (
                1 if COUNTER >= DROWSY_FRAME_THRESHOLD else 0
            )

            # -----------------------------------------------
            # YAWN DETECTION
            # -----------------------------------------------

            if mar > MAR_THRESHOLD:
                YAWN_COUNTER += 1
            else:
                if YAWN_COUNTER >= YAWN_FRAME_THRESHOLD:
                    TOTAL_YAWNS += 1

                YAWN_COUNTER = 0

            # -----------------------------------------------
            # SAVE FRAME DATA
            # -----------------------------------------------

            current_time = round(time.time(), 2)

            csv_writer.writerow([
                current_time,
                round(ear, 3),
                round(mar, 3),
                TOTAL_BLINKS,
                TOTAL_YAWNS,
                drowsy_status
            ])

            csv_file.flush()

    else:
        # If face is lost, reset the eye-closure state.
        COUNTER = 0
        EYE_CLOSED = False
        YAWN_COUNTER = 0

        cv2.putText(
            frame,
            "NO FACE DETECTED",
            (30, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 0, 255),
            2
        )

    return frame


# ============================================================
# RESET DETECTION COUNTERS
# ============================================================

def reset_detection_counters():
    global COUNTER
    global TOTAL_BLINKS
    global EYE_CLOSED
    global YAWN_COUNTER
    global TOTAL_YAWNS

    COUNTER = 0
    TOTAL_BLINKS = 0
    EYE_CLOSED = False
    YAWN_COUNTER = 0
    TOTAL_YAWNS = 0

    ear_history.clear()
    stop_alarm()


# ============================================================
# CLEANUP
# ============================================================

def close_detector():
    try:
        stop_alarm()
        face_mesh.close()
    except Exception:
        pass

    try:
        if not csv_file.closed:
            csv_file.flush()
            csv_file.close()
    except Exception:
        pass

    try:
        if SOUND_READY:
            pygame.mixer.quit()
    except Exception:
        pass
