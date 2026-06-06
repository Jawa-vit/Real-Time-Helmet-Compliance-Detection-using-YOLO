# 🦺 SafeGuard — Construction Helmet Detection System

A real-time AI-powered PPE compliance monitor for construction sites.

---

## 📁 Project Structure

```
helmet_project/
├── ai_model/
│   ├── train.py          ← Train YOLOv8 on helmet dataset
│   ├── detector.py       ← Live camera detection + alert system
│   └── requirements.txt
├── backend/
│   ├── app.py            ← Flask API + WebSocket server
│   ├── requirements.txt
│   └── static/
│       └── index.html    ← Supervisor dashboard (auto-served)
└── README.md
```

---

## ⚡ Quick Start

### Step 1 — Install AI Model dependencies
```bash
cd ai_model
pip install -r requirements.txt
```

### Step 2 — Train the model
```bash
# Get your free API key from roboflow.com
python train.py --api-key YOUR_ROBOFLOW_KEY --epochs 50
# This produces: runs/detect/helmet_detector/weights/best.pt
```

### Step 3 — Install Backend dependencies
```bash
cd ../backend
pip install -r requirements.txt
```

### Step 4 — Copy dashboard + start backend
```bash
# Copy the frontend static files into backend/static/
cp -r ../frontend/static/* static/

# Start the backend
python app.py
# Dashboard at http://localhost:5000
```

### Step 5 — Copy trained weights + start detector
```bash
cd ../ai_model
cp runs/detect/helmet_detector/weights/best.pt .

# Start live detection
python detector.py
```

---

## 🎛 Config (in detector.py)

| Setting         | Default              | Description                        |
|-----------------|----------------------|------------------------------------|
| `BACKEND_URL`   | http://localhost:5000| Where to send violations           |
| `MODEL_PATH`    | best.pt              | Path to your trained weights       |
| `CAMERA_ID`     | 0                    | 0=webcam, or RTSP URL for IP cam   |
| `ALERT_COOLDOWN`| 10 seconds           | Delay between repeated alerts      |
| `CONFIDENCE`    | 0.5                  | Detection confidence threshold     |
| `ZONE_NAME`     | Zone A - Main Site   | Label shown in dashboard           |

### Using an IP Camera (RTSP)
```python
CAMERA_ID = "rtsp://admin:password@192.168.1.100:554/stream"
```

### Multiple Cameras = Multiple detector.py instances
```bash
# Terminal 1 — Gate camera
ZONE_NAME="Zone A - Entry Gate" CAMERA_ID=0 python detector.py

# Terminal 2 — Rooftop camera
ZONE_NAME="Zone B - Rooftop" CAMERA_ID=1 python detector.py
```

---

## 📊 Dashboard Features

- **Live violation log** — real-time updates via WebSocket
- **Hourly chart** — violation frequency over last 24h
- **Zone chart** — which areas have most violations
- **Camera status** — online/offline per zone
- **Snapshot viewer** — click any violation to see the photo
- **Alert banner** — flashes red when violation occurs

---

## 🚀 Tech Stack

| Layer     | Tech                                    |
|-----------|-----------------------------------------|
| AI Model  | YOLOv8 (Ultralytics), OpenCV, PyTorch   |
| Alerts    | pyttsx3 (voice), WebSocket (dashboard)  |
| Backend   | Flask, Flask-SocketIO, SQLite           |
| Frontend  | Vanilla JS, Chart.js, Socket.IO         |

---

## 🔮 Next Upgrades

- [ ] Twilio SMS alerts to supervisor phone
- [ ] Face recognition to identify specific workers
- [ ] Safety vest + gloves detection
- [ ] Mobile app (Flutter)
- [ ] Multi-site cloud deployment (AWS/GCP)
- [ ] PDF compliance reports (auto-generated daily)
