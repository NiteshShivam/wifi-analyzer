"""Business logic: decides who is new, who joined, who left. Uses a scanner and a database."""
import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Event:
    mac: str
    kind: str  # "new", "joined" or "left"
    ts: float
    label: str  # name, hostname or MAC: whatever is best to show a human


class DeviceMonitor:
    def __init__(self, db, scanner, interval=30, offline_after_misses=2):
        self.db = db
        self.scanner = scanner
        self.interval = interval
        self.offline_after_misses = offline_after_misses
        self._listeners = []

    # ---------- extension point ----------

    def on_event(self, callback):
        """Register a function that is called with an Event whenever something happens.

        This is how you add features without touching this class:
        email alerts, Telegram messages, a sound, a log file...
        """
        self._listeners.append(callback)

    def _emit(self, mac, kind, ts):
        self.db.add_event(mac, kind, ts)
        device = self.db.get_device(mac) or {}
        label = device.get("name") or device.get("hostname") or mac
        event = Event(mac, kind, ts, label)
        for callback in self._listeners:
            try:
                callback(event)
            except Exception as e:  # a broken listener must never stop scanning
                print(f"[monitor] listener error: {e}")

    # ---------- the core logic ----------

    def scan_once(self):
        """Run one scan and update the database. Returns how many devices were seen."""
        seen = {host.mac: host for host in self.scanner.scan()}
        known = self.db.get_device_map()
        now = time.time()

        for mac, host in seen.items():
            device = known.get(mac)
            if device is None:  # never seen before
                hostname = self.scanner.resolve_hostname(host.ip)
                self.db.add_device(mac, host.ip, hostname, now)
                self._emit(mac, "new", now)
                self._emit(mac, "joined", now)
            else:
                hostname = device["hostname"] or self.scanner.resolve_hostname(host.ip)
                self.db.mark_seen(mac, host.ip, hostname, now)
                if not device["online"]:  # was offline, now back
                    self._emit(mac, "joined", now)

        for mac, device in known.items():
            if mac in seen or not device["online"]:
                continue
            misses = device["misses"] + 1  # missed this scan
            if misses >= self.offline_after_misses:
                self.db.mark_offline(mac, misses)
                self._emit(mac, "left", now)
            else:
                self.db.set_misses(mac, misses)

        return len(seen)

    # ---------- running forever ----------

    def run_forever(self):
        while True:
            try:
                print(f"[scan] {self.scan_once()} devices online")
            except Exception as e:  # keep the loop alive no matter what
                print(f"[scan] error: {e}")
            time.sleep(self.interval)

    def start(self):
        """Run the scan loop in a background thread."""
        thread = threading.Thread(target=self.run_forever, daemon=True)
        thread.start()
        return thread