from flask import Flask, request, jsonify, render_template_string
from datetime import datetime, timezone
from threading import Lock
import os
import json

app = Flask(__name__)

DATA_FILE = os.path.join(os.path.dirname(__file__), "latest_device_ip.json")
data_lock = Lock()

latest_data = {
    "ip": None,
    "updated_at": None,
    "raw": None
}


def now_iso():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def load_data():
    global latest_data
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                if isinstance(saved, dict):
                    latest_data["ip"] = saved.get("ip")
                    latest_data["updated_at"] = saved.get("updated_at")
                    latest_data["raw"] = saved.get("raw")
        except Exception as e:
            print("Failed to load saved data:", e)


def save_data():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(latest_data, f, indent=2)


@app.route("/", methods=["GET"])
def home():
    ip = latest_data.get("ip")
    updated_at = latest_data.get("updated_at")

    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>ESP32 IP Tracker</title>
        <style>
            body { font-family: Arial, sans-serif; background: #f6f7fb; margin: 0; padding: 40px; }
            .card { max-width: 720px; margin: auto; background: white; padding: 24px; border-radius: 16px; box-shadow: 0 10px 30px rgba(0,0,0,0.08); }
            h1 { margin-top: 0; }
            .box { background: #f2f4f8; padding: 14px; border-radius: 12px; margin: 12px 0; }
            code { font-size: 1.05em; }
            a { color: #0b66ff; text-decoration: none; }
        </style>
    </head>
    <body>
        <div class="card">
            <h1>ESP32-CAM IP Tracker</h1>
            <p>This server stores the latest IP sent by the ESP32-CAM.</p>
            <div class="box">
                <strong>Latest IP:</strong> {{ ip if ip else "Not received yet" }}
            </div>
            <div class="box">
                <strong>Last Update:</strong> {{ updated_at if updated_at else "N/A" }}
            </div>
            <p>
                JSON API: <a href="/latest_ip">/latest_ip</a>
            </p>
        </div>
    </body>
    </html>
    """
    return render_template_string(html, ip=ip, updated_at=updated_at)


@app.route("/report_ip", methods=["POST"])
def report_ip():
    """
    ESP32 should POST JSON like:
    {
        "ip": "192.168.1.55"
    }
    """
    data = request.get_json(silent=True)

    if not data or not isinstance(data, dict):
        return jsonify({
            "status": "error",
            "message": "Invalid or missing JSON body"
        }), 400

    ip = data.get("ip")
    if not ip or not isinstance(ip, str):
        return jsonify({
            "status": "error",
            "message": "Field 'ip' is required and must be a string"
        }), 400

    with data_lock:
        latest_data["ip"] = ip.strip()
        latest_data["updated_at"] = now_iso()
        latest_data["raw"] = data
        try:
            save_data()
        except Exception as e:
            return jsonify({
                "status": "error",
                "message": f"Saved in memory but failed to write file: {str(e)}"
            }), 500

    return jsonify({
        "status": "ok",
        "message": "IP received and stored",
        "ip": latest_data["ip"],
        "updated_at": latest_data["updated_at"]
    }), 200


@app.route("/latest_ip", methods=["GET"])
def latest_ip():
    with data_lock:
        return jsonify({
            "status": "ok",
            "ip": latest_data["ip"],
            "updated_at": latest_data["updated_at"],
            "raw": latest_data["raw"]
        }), 200


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
    load_data()
    app.run(host="0.0.0.0", port=5000, debug=True)
