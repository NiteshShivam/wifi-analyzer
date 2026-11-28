"""Web layer + entry point. Run with:  python app.py"""
from flask import Flask, jsonify, request

from database import Database
from monitor import DeviceMonitor
from network import NetworkScanner


def create_app(db, monitor):
    """Build the Flask app. The database and monitor are passed in, not hard-coded."""
    app = Flask(__name__, static_folder="static")

    @app.route("/")
    def index():
        return app.send_static_file("index.html")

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

    @app.route("/api/scan", methods=["POST"])
    def api_scan():
        return jsonify({"devices_found": monitor.scan_once()})

    return app


def main():
    db = Database("devices.db")
    monitor = DeviceMonitor(db, NetworkScanner(), interval=30)

    # Example of extending without touching any other file:
    monitor.on_event(lambda e: print(f"[event] {e.label}: {e.kind}"))

    monitor.start()
    print("Dashboard running at http://localhost:5000  (Ctrl+C to stop)")
    # host 0.0.0.0 lets your phone open it too: http://<this-computer-ip>:5000
    create_app(db, monitor).run(host="0.0.0.0", port=5000, debug=False)


if __name__ == "__main__":
    main()