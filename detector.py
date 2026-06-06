"""
Helmet Detection AI Model
Uses YOLOv8 for real-time PPE detection
"""

import cv2
import time
import threading
import requests
import base64
from datetime import datetime
from ultralytics import YOLO
import pyttsx3
from pathlib import Path

# ================= CONFIG =================

MODEL_PATH = "best.pt"

CAMERA_ID = "test_model1.mp4"         # 0 = webcam | "rtsp://..." = IP cam | "video.mp4" = file

CONFIDENCE = 0.60           # lower = more detections, higher = more accurate

ALERT_COOLDOWN    = 10      # seconds between voice alerts
VIOLATION_COOLDOWN = 30     # seconds between snapshot logs

API_URL   = "http://localhost:5000"
ZONE_NAME = "Zone A - Main Site"

# ==========================================


class AlertEngine:

    def __init__(self):
        self.last_alert_time = 0
        try:
            self.engine = pyttsx3.init()
            self.engine.setProperty("rate", 160)
        except Exception as e:
            print(f"⚠ Voice alert unavailable: {e}")
            self.engine = None

    def trigger(self, zone: str):
        now = time.time()
        if now - self.last_alert_time < ALERT_COOLDOWN:
            return
        self.last_alert_time = now

        msg = (
            f"Warning! Worker detected without helmet in {zone}. "
            f"Please wear your helmet immediately."
        )
        print(f"\n🚨 ALERT [{datetime.now().strftime('%H:%M:%S')}]: {msg}")

        if self.engine:
            threading.Thread(target=self._speak, args=(msg,), daemon=True).start()

    def _speak(self, msg: str):
        try:
            self.engine.say(msg)
            self.engine.runAndWait()
        except Exception as e:
            print(f"Voice error: {e}")


class ViolationLogger:

    def __init__(self, save_dir: str = "violations"):
        # ✅ FIX: was missing __init__, so self.save_dir never existed → crash
        self.save_dir = Path(save_dir)
        self.save_dir.mkdir(exist_ok=True)

    def log(self, frame, zone: str):
        ts = datetime.now()
        filename = ts.strftime("%Y%m%d_%H%M%S") + ".jpg"
        filepath = self.save_dir / filename

        # Save locally first
        cv2.imwrite(str(filepath), frame)

        # Send to backend
        try:
            _, buf = cv2.imencode(".jpg", frame)
            img_b64 = base64.b64encode(buf).decode("utf-8")

            requests.post(
                f"{API_URL}/api/violation",
                json={
                    "timestamp": ts.isoformat(),
                    "zone": zone,
                    "violation_type": "NO_HELMET",
                    "filename": filename,
                    "snapshot": img_b64,
                },
                timeout=5,
            )
            print("✅ Violation sent to dashboard")

        except Exception as e:
            print(f"❌ Dashboard offline, saved locally → {filepath} | {e}")

        return filepath


def draw_box(frame, box, label: str, color: tuple):
    x1, y1, x2, y2 = map(int, box.xyxy[0])
    conf = float(box.conf[0])

    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

    text = f"{label}  {conf:.0%}"
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)

    cv2.rectangle(frame, (x1, y1 - th - 10), (x1 + tw + 10, y1), color, -1)
    cv2.putText(
        frame, text, (x1 + 5, y1 - 5),
        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2
    )


def draw_hud(frame, helmet_count: int, no_helmet_count: int, zone: str):
    h, w = frame.shape[:2]

    # Top bar
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 60), (20, 20, 20), -1)
    frame[:] = cv2.addWeighted(overlay, 0.7, frame, 0.3, 0)

    timestamp = datetime.now().strftime("%Y-%m-%d  %H:%M:%S")
    cv2.putText(frame, zone, (10, 40),
                cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 200, 100), 2)
    cv2.putText(frame, timestamp, (w - 280, 40),
                cv2.FONT_HERSHEY_DUPLEX, 0.6, (220, 220, 220), 1)

    # Bottom bar
    cv2.rectangle(frame, (0, h - 50), (w, h), (20, 20, 20), -1)

    if no_helmet_count > 0:
        text  = f"  VIOLATION — {no_helmet_count} WITHOUT HELMET"
        color = (0, 0, 255)
    elif helmet_count > 0:
        text  = f"  SAFE — {helmet_count} COMPLIANT"
        color = (0, 220, 60)
    else:
        text  = "  NO WORKER DETECTED"
        color = (0, 220, 220)

    cv2.putText(frame, text, (10, h - 15),
                cv2.FONT_HERSHEY_DUPLEX, 0.8, color, 2)


def send_heartbeat(zone: str):
    """Tells the dashboard this camera is still online."""
    try:
        requests.post(
            f"{API_URL}/api/camera/heartbeat",
            json={"zone": zone},
            timeout=1,
        )
    except Exception:
        pass  # Backend might not be running yet; that's okay


def run_detector():
    print("Loading YOLO model...")
    model = YOLO(MODEL_PATH)

    print("\nModel classes:")
    for k, v in model.names.items():
        print(f"  {k} → {v}")
    print()

    cap = cv2.VideoCapture(CAMERA_ID)
    if not cap.isOpened():
        print(f"❌ Cannot open camera/video: {CAMERA_ID}")
        return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    alert  = AlertEngine()
    logger = ViolationLogger()           # ✅ now properly initialised

    next_violation_time = 0
    heartbeat_interval  = 10            # send heartbeat every 10 s
    last_heartbeat      = 0

    print(f"✅ Detector running — {ZONE_NAME}")
    print("Press Q to quit\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Camera read failed / video ended")
            break

        # Heartbeat (non-blocking)
        now = time.time()
        if now - last_heartbeat > heartbeat_interval:
            threading.Thread(target=send_heartbeat, args=(ZONE_NAME,), daemon=True).start()
            last_heartbeat = now

        # Run detection
        results = model.predict(
            source=frame,
            conf=CONFIDENCE,
            imgsz=640,
            verbose=False,
        )

        helmet_count    = 0
        no_helmet_count = 0

        for box in results[0].boxes:
            cls   = int(box.cls[0])
            label = model.names[cls]

            # head (no helmet)
            if label in ("head", "NO-Hardhat", "no-helmet", "no_helmet"):
                no_helmet_count += 1
                draw_box(frame, box, "NO HELMET ⚠", (0, 0, 255))
                print(f"  Detected: NO HELMET  conf={float(box.conf[0]):.2f}")

            # helmet
            elif label in ("helmet", "Hardhat", "hard-hat"):
                helmet_count += 1
                draw_box(frame, box, "HELMET ✓", (0, 220, 60))
                print(f"  Detected: HELMET     conf={float(box.conf[0]):.2f}")

            # person — draw faint box only, don't count
            elif label == "person":
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                cv2.rectangle(frame, (x1, y1), (x2, y2), (100, 100, 100), 1)

        draw_hud(frame, helmet_count, no_helmet_count, ZONE_NAME)

        # Trigger alert + log if violation
        if no_helmet_count > 0:
            alert.trigger(ZONE_NAME)
            if time.time() > next_violation_time:
                logger.log(frame, ZONE_NAME)
                next_violation_time = time.time() + VIOLATION_COOLDOWN

        cv2.imshow("Helmet Detection System", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()
    print("Detector stopped.")


if __name__ == "__main__":
    run_detector()