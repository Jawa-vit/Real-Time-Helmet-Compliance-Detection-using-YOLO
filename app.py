"""
Backend API — Flask
Receives violations from detector.py
Serves all dashboard data including charts
"""

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO
import sqlite3
import base64
from pathlib import Path
from datetime import datetime, timedelta

# ==========================================================
# Flask Setup
# ==========================================================

app = Flask(
    __name__,
    static_folder="static",
    static_url_path=""
)

CORS(app)

socketio = SocketIO(app, cors_allowed_origins="*")

# ==========================================================
# Config
# ==========================================================

DB_PATH      = "violations.db"
SNAPSHOT_DIR = Path("snapshots")
SNAPSHOT_DIR.mkdir(exist_ok=True)

# ==========================================================
# Database
# ==========================================================


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:

        db.execute("""
            CREATE TABLE IF NOT EXISTS violations (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp      TEXT    NOT NULL,
                zone           TEXT    NOT NULL,
                violation_type TEXT    DEFAULT 'NO_HELMET',
                filename       TEXT,
                created        TEXT    DEFAULT (datetime('now'))
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS camera_status (
                zone      TEXT PRIMARY KEY,
                status    TEXT DEFAULT 'online',
                last_seen TEXT
            )
        """)

        db.commit()

    print("✅ Database Ready")


# ==========================================================
# Routes — Pages
# ==========================================================


@app.route("/")
def index():
    return send_from_directory("static", "index.html")


# ==========================================================
# Receive Violation (called by detector.py)
# ==========================================================


@app.route("/api/violation", methods=["POST"])
def receive_violation():

    data = request.get_json()

    ts             = data.get("timestamp",      datetime.now().isoformat())
    zone           = data.get("zone",           "Unknown")
    violation_type = data.get("violation_type", "NO_HELMET")
    filename       = data.get("filename",       "")
    snapshot       = data.get("snapshot",       "")

    # Save snapshot image
    if snapshot:
        try:
            img_data = base64.b64decode(snapshot)
            (SNAPSHOT_DIR / filename).write_bytes(img_data)
        except Exception as e:
            print(f"Snapshot save error: {e}")

    # Persist to DB
    with get_db() as db:

        db.execute(
            "INSERT INTO violations (timestamp, zone, violation_type, filename) VALUES (?, ?, ?, ?)",
            (ts, zone, violation_type, filename)
        )

        db.execute("""
            INSERT INTO camera_status (zone, status, last_seen)
            VALUES (?, 'online', ?)
            ON CONFLICT(zone) DO UPDATE SET status='online', last_seen=excluded.last_seen
        """, (zone, ts))

        db.commit()

    # Push to dashboard in real time
    socketio.emit("new_violation", {
        "timestamp":      ts,
        "zone":           zone,
        "violation_type": violation_type,
        "filename":       filename,
    })

    print(f"🚨 Violation Logged | {zone} | {violation_type} | {ts}")
    return jsonify({"success": True})


# ==========================================================
# Violations List
# ==========================================================


@app.route("/api/violations")
def get_violations():

    hours = int(request.args.get("hours", 24))
    since = (datetime.now() - timedelta(hours=hours)).isoformat()

    with get_db() as db:
        rows = db.execute(
            "SELECT * FROM violations WHERE timestamp >= ? ORDER BY timestamp DESC LIMIT 200",
            (since,)
        ).fetchall()

    return jsonify([dict(r) for r in rows])


# ==========================================================
# Stats (used by dashboard cards + charts)
# ==========================================================


@app.route("/api/stats")
def get_stats():

    with get_db() as db:

        # All-time total
        total = db.execute(
            "SELECT COUNT(*) AS c FROM violations"
        ).fetchone()["c"]

        # Today's count
        today_start = datetime.now().replace(hour=0, minute=0, second=0).isoformat()
        today = db.execute(
            "SELECT COUNT(*) AS c FROM violations WHERE timestamp >= ?",
            (today_start,)
        ).fetchone()["c"]

        # ✅ FIX: was missing from original — dashboard charts broke because
        #         index.html reads sData.hourly and sData.by_zone but backend never sent them

        # Violations per hour (last 24 h) → bar chart
        hourly_rows = db.execute("""
            SELECT strftime('%H', timestamp) AS hour, COUNT(*) AS count
            FROM violations
            WHERE timestamp >= datetime('now', '-24 hours')
            GROUP BY hour
            ORDER BY hour
        """).fetchall()
        hourly = {row["hour"]: row["count"] for row in hourly_rows}

        # Violations per zone (last 7 days) → doughnut chart
        zone_rows = db.execute("""
            SELECT zone, COUNT(*) AS count
            FROM violations
            WHERE timestamp >= datetime('now', '-7 days')
            GROUP BY zone
            ORDER BY count DESC
        """).fetchall()
        by_zone = [{"zone": r["zone"], "count": r["count"]} for r in zone_rows]

        # Daily totals (last 7 days) — spare data for future use
        daily_rows = db.execute("""
            SELECT DATE(timestamp) AS day, COUNT(*) AS count
            FROM violations
            WHERE timestamp >= datetime('now', '-7 days')
            GROUP BY day
            ORDER BY day
        """).fetchall()
        daily = [{"day": r["day"], "count": r["count"]} for r in daily_rows]

        # Camera status
        cameras = db.execute("SELECT * FROM camera_status").fetchall()

    return jsonify({
        "total_violations": total,
        "today_violations":  today,
        "hourly":            hourly,      # ✅ added
        "by_zone":           by_zone,     # ✅ added
        "daily":             daily,
        "cameras":           [dict(c) for c in cameras],
    })


# ==========================================================
# Snapshots
# ==========================================================


@app.route("/api/snapshot/<filename>")
def get_snapshot(filename):
    return send_from_directory(str(SNAPSHOT_DIR), filename)


# ==========================================================
# Camera Heartbeat
# ==========================================================


@app.route("/api/camera/heartbeat", methods=["POST"])
def camera_heartbeat():

    data = request.get_json()
    zone = data.get("zone", "Unknown")
    now  = datetime.now().isoformat()

    with get_db() as db:
        db.execute("""
            INSERT INTO camera_status (zone, status, last_seen)
            VALUES (?, 'online', ?)
            ON CONFLICT(zone) DO UPDATE SET status='online', last_seen=excluded.last_seen
        """, (zone, now))
        db.commit()

    return jsonify({"success": True})


# ==========================================================
# WebSocket Events
# ==========================================================


@socketio.on("connect")
def on_connect():
    print("📡 Dashboard client connected")


@socketio.on("disconnect")
def on_disconnect():
    print("📡 Dashboard client disconnected")


# ==========================================================
# Main
# ==========================================================

if __name__ == "__main__":
    init_db()
    print("🚀 Backend running → http://localhost:5000")
    socketio.run(
        app,
        host="0.0.0.0",
        port=5000,
        debug=True,
        allow_unsafe_werkzeug=True
    )