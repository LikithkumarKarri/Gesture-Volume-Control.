"""Gesture-based system volume control using OpenCV, MediaPipe, Flask and Pycaw.

Designed for Windows because Pycaw controls the Windows audio endpoint.
"""
from __future__ import annotations

from collections import deque
from ctypes import POINTER, cast
import math
import platform
import threading
import time

import cv2
import mediapipe as mp
import numpy as np
from flask import Flask, Response, jsonify, render_template, request

if platform.system() != "Windows":
    raise RuntimeError(
        "System-volume control in this project uses Pycaw and currently requires Windows 10/11."
    )

from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

app = Flask(__name__)

# Windows audio endpoint setup
speakers = AudioUtilities.GetSpeakers()
audio_interface = speakers.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
volume_interface = cast(audio_interface, POINTER(IAudioEndpointVolume))
volume_min, volume_max, _ = volume_interface.GetVolumeRange()

mp_hands = mp.solutions.hands
hand_tracker = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    min_detection_confidence=0.7,
    min_tracking_confidence=0.85,
)
mp_draw = mp.solutions.drawing_utils


class GestureVolumeController:
    """Captures webcam frames and maps thumb/index distance to system volume."""

    def __init__(self) -> None:
        self.cap = None
        self.lock = threading.RLock()
        self.volume_history = deque(maxlen=8)
        self.distance_history = deque(maxlen=50)
        self.detected_distances = deque(maxlen=100)
        self.response_times = deque(maxlen=20)
        self.last_volume = 50.0
        self.is_locked = False
        self.gesture_state = "No hand"
        self.fps = 0.0
        self.last_fps_time = time.time()
        self.frame_count = 0
        self.auto_min_distance = 20.0
        self.auto_max_distance = 200.0
        self.manual_min_distance = 20
        self.manual_max_distance = 200
        self.calibration_mode = "auto"
        self.last_gesture = "No hand"
        self.gesture_candidate = "No hand"
        self.gesture_candidate_since = time.time()

    @staticmethod
    def calculate_distance(p1, p2):
        return math.hypot(p1[0] - p2[0], p1[1] - p2[1])

    def initialize_camera(self):
        if self.cap is None or not self.cap.isOpened():
            self.cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.cap.set(cv2.CAP_PROP_FPS, 20)
            if not self.cap.isOpened():
                raise RuntimeError(
                    "Could not open webcam. Close other camera apps and check Windows camera permissions."
                )

    def detect_gesture(self, landmarks):
        # MediaPipe landmark indices: thumb tip=4, index tip=8.
        tips = [4, 8, 12, 16, 20]
        pips = [3, 6, 10, 14, 18]
        extended = 0

        # This simple orientation check is intended for a hand facing the camera.
        if landmarks[4][0] < landmarks[3][0]:
            extended += 1
        for tip, pip in zip(tips[1:], pips[1:]):
            if landmarks[tip][1] < landmarks[pip][1]:
                extended += 1

        gap = self.calculate_distance(landmarks[4], landmarks[8])
        if gap < 30:
            candidate = "Pinch"
        elif extended >= 4:
            candidate = "Open Hand"
        elif extended <= 1:
            candidate = "Closed Hand"
        else:
            candidate = "Partial"

        now = time.time()
        if candidate != self.gesture_candidate:
            self.gesture_candidate = candidate
            self.gesture_candidate_since = now
        if now - self.gesture_candidate_since >= 0.25:
            self.last_gesture = candidate
        return self.last_gesture

    def update_calibration(self, distance):
        self.detected_distances.append(distance)
        if len(self.detected_distances) >= 20:
            values = sorted(self.detected_distances)
            low = values[max(0, int(len(values) * 0.05))]
            high = values[min(len(values) - 1, int(len(values) * 0.95))]
            if high > low + 20:
                self.auto_min_distance = max(15.0, low)
                self.auto_max_distance = min(300.0, high)

    def map_distance_to_volume(self, distance):
        if self.calibration_mode == "auto":
            low, high = self.auto_min_distance, self.auto_max_distance
        else:
            low, high = self.manual_min_distance, self.manual_max_distance
        if high <= low:
            high = low + 1
        ratio = (distance - low) / (high - low)
        return max(0.0, min(100.0, ratio * 100.0))

    @staticmethod
    def get_volume_level(value):
        if value <= 25:
            return "LOW"
        if value <= 65:
            return "MEDIUM"
        return "HIGH"

    def set_system_volume(self, percent):
        percent = max(0.0, min(100.0, float(percent)))
        level = volume_min + (percent / 100.0) * (volume_max - volume_min)
        volume_interface.SetMasterVolumeLevel(level, None)

    def generate_frames(self):
        try:
            self.initialize_camera()
            while True:
                started = time.time()
                ok, frame = self.cap.read()
                if not ok:
                    time.sleep(0.03)
                    continue

                frame = cv2.flip(cv2.resize(frame, (640, 480)), 1)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = hand_tracker.process(rgb)
                hand_detected = bool(results.multi_hand_landmarks)

                if hand_detected:
                    hand = results.multi_hand_landmarks[0]
                    height, width = frame.shape[:2]
                    points = [(int(lm.x * width), int(lm.y * height)) for lm in hand.landmark]
                    mp_draw.draw_landmarks(frame, hand, mp_hands.HAND_CONNECTIONS)

                    thumb, index = points[4], points[8]
                    distance = self.calculate_distance(thumb, index)
                    self.distance_history.append(distance)
                    self.gesture_state = self.detect_gesture(points)

                    cv2.circle(frame, thumb, 7, (255, 0, 0), -1)
                    cv2.circle(frame, index, 7, (0, 0, 255), -1)
                    cv2.line(frame, thumb, index, (255, 255, 0), 2)
                    cv2.putText(frame, f"Gap: {distance:.0f}px", (10, 55),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

                    # Closed hand pauses gesture updates; open hand resumes them.
                    if self.gesture_state == "Closed Hand":
                        self.is_locked = True
                    elif self.gesture_state == "Open Hand":
                        self.is_locked = False

                    if not self.is_locked:
                        if self.calibration_mode == "auto":
                            self.update_calibration(distance)
                        value = self.map_distance_to_volume(distance)
                        self.volume_history.append(value)
                        if len(self.volume_history) >= 3:
                            smoothed = sum(self.volume_history) / len(self.volume_history)
                            self.last_volume = smoothed
                            self.set_system_volume(smoothed)
                else:
                    self.gesture_state = "No hand"

                self.frame_count += 1
                now = time.time()
                if now - self.last_fps_time >= 1:
                    self.fps = self.frame_count / (now - self.last_fps_time)
                    self.frame_count = 0
                    self.last_fps_time = now

                self.response_times.append((time.time() - started) * 1000)
                cv2.putText(frame, f"FPS: {self.fps:.1f}", (10, 25),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                ok, encoded = cv2.imencode(".jpg", frame)
                if not ok:
                    continue
                yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" +
                       encoded.tobytes() + b"\r\n")
        finally:
            self.release_camera()

    def release_camera(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None

    def get_metrics(self):
        with self.lock:
            average_response = (
                sum(self.response_times) / len(self.response_times)
                if self.response_times else 0.0
            )
            return {
                "volume": round(self.last_volume, 1),
                "distance": round(self.distance_history[-1], 1) if self.distance_history else 0,
                "distance_history": list(self.distance_history),
                "fps": round(self.fps, 1),
                "gesture": self.gesture_state,
                "locked": self.is_locked,
                "volume_level": self.get_volume_level(self.last_volume),
                "response_time": round(average_response, 1),
                "auto_min": round(self.auto_min_distance, 1),
                "auto_max": round(self.auto_max_distance, 1),
                "manual_min": self.manual_min_distance,
                "manual_max": self.manual_max_distance,
                "calibration_mode": self.calibration_mode,
            }


controller = GestureVolumeController()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/video_feed")
def video_feed():
    return Response(
        controller.generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame",
    )


@app.route("/metrics")
def metrics():
    return jsonify(controller.get_metrics())


@app.route("/set_calibration", methods=["POST"])
def set_calibration():
    data = request.get_json(silent=True) or {}
    mode = data.get("mode", "auto")
    if mode not in ("auto", "manual"):
        return jsonify({"success": False, "error": "Invalid calibration mode"}), 400

    if mode == "manual":
        try:
            low = int(data.get("min", 20))
            high = int(data.get("max", 200))
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "Distances must be whole numbers"}), 400
        if low < 1 or high <= low:
            return jsonify({"success": False, "error": "Maximum distance must exceed minimum"}), 400
        controller.manual_min_distance = low
        controller.manual_max_distance = high

    controller.calibration_mode = mode
    return jsonify({"success": True})


@app.route("/toggle_lock", methods=["POST"])
def toggle_lock():
    controller.is_locked = not controller.is_locked
    return jsonify({"locked": controller.is_locked})


if __name__ == "__main__":
    print("Open http://127.0.0.1:5000 in your browser.")
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
