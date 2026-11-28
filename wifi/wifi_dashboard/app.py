"""Web layer + entry point. Run with:  python app.py"""
import os

from flask import Flask, jsonify, request, send_from_directory

from database import Database
from monitor import DeviceMonitor
from network import NetworkScanner
from traffic import TrafficMonitor

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def create_app(db, monitor, traffic=None):
    """Build the Flask app. The database, monitor and traffic are passed in, not hard-coded."""
    app = Flask(__name__)

    @app.route("/")
    def index():
        # Look in static/ first, then next to app.py, so a misplaced file still works.
        for folder in (os.path.join(BASE_DIR, "static"), BASE_DIR):
            if os.path.isfile(os.path.join(folder, "index.html")):
                return send_from_directory(folder, "index.html")
        message = (
            "index.html was not found.\n\n"
            f"app.py is in:  {BASE_DIR}\n"
            f"Looked in:     {os.path.join(BASE_DIR, 'static')}\n"
            f"and in:        {BASE_DIR}\n\n"
            f"Files next to app.py: {sorted(os.listdir(BASE_DIR))}\n"
        )
        return message, 404, {"Content-Type": "text/plain; charset=utf-8"}

    @app.route("/api/devices")
    def api_devices():
        return jsonify(db.get_devices())

    @app.route("/api/events")
    def api_events():
        return jsonify(db.get_events())

    @app.route("/api/devices/<mac>/name", methods=["POST"])
    def api_rename(mac):
        name = (request.get_json(silent=True) or {}).get("name", "").strip()[:60]
        db.rename(mac, name)
        return jsonify({"ok": True})

    @app.route("/api/traffic")
    def api_traffic():
        if traffic is None:
            return jsonify({"samples": [], "window": 0, "total_down": 0, "total_up": 0})
        return jsonify(traffic.snapshot())

    @app.route("/api/scan", methods=["POST"])
    def api_scan():
        return jsonify({"devices_found": monitor.scan_once()})

    return app


def main():
    db = Database("devices.db")
    monitor = DeviceMonitor(db, NetworkScanner(), interval=30)

    # Example of extending without touching any other file:
    monitor.on_event(lambda e: print(f"[event] {e.label}: {e.kind}"))

    traffic = TrafficMonitor(interval=2)

    monitor.start()
    traffic.start()
    print("Dashboard running at http://localhost:5000  (Ctrl+C to stop)")
    # host 0.0.0.0 lets your phone open it too: http://<this-computer-ip>:5000
    create_app(db, monitor, traffic).run(host="0.0.0.0", port=5000, debug=False)


if __name__ == "__main__":
    main()