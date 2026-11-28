"""Traffic layer: measures how much data THIS computer sends and receives.

It cannot see other devices' traffic. For that you need the router (see README).
"""
import threading
import time
from collections import deque

import psutil


class TrafficMonitor:
    def __init__(self, interval=2, history_seconds=600):
        self.interval = interval
        self.history_seconds = history_seconds
        self._samples = deque(maxlen=max(1, history_seconds // interval))
        self._lock = threading.Lock()
        self._last = None      # (time, bytes_recv, bytes_sent) from the previous sample
        self._first = None     # counters at start, to work out totals since start

    # ---------- reading the OS counters ----------

    @staticmethod
    def _read():
        """Total (bytes_received, bytes_sent) across real network interfaces.

        Loopback is skipped, otherwise the dashboard's own page requests
        to localhost would be counted as traffic.
        """
        received = sent = 0
        for name, counters in psutil.net_io_counters(pernic=True).items():
            if name.lower().startswith(("lo", "loopback")):
                continue
            received += counters.bytes_recv
            sent += counters.bytes_sent
        return received, sent

    # ---------- sampling ----------

    def sample(self, now=None):
        """Take one measurement. Speed = bytes since the last sample / seconds since then."""
        now = time.time() if now is None else now
        received, sent = self._read()

        if self._first is None:
            self._first = (received, sent)

        if self._last is not None:
            last_time, last_received, last_sent = self._last
            seconds = now - last_time
            if seconds > 0:
                # max(0, ...) protects against counters that reset (e.g. adapter restarted)
                down = max(0, received - last_received) / seconds
                up = max(0, sent - last_sent) / seconds
                with self._lock:
                    self._samples.append({"ts": now, "down": down, "up": up})

        self._last = (now, received, sent)

    def snapshot(self):
        """Everything the web page needs, as plain data."""
        with self._lock:
            samples = list(self._samples)
        first_received, first_sent = self._first or (0, 0)
        last_received, last_sent = (self._last[1], self._last[2]) if self._last else (0, 0)
        return {
            "samples": samples,
            "window": self.history_seconds,
            "total_down": max(0, last_received - first_received),
            "total_up": max(0, last_sent - first_sent),
        }

    # ---------- running forever ----------

    def run_forever(self):
        while True:
            try:
                self.sample()
            except Exception as e:  # keep the loop alive no matter what
                print(f"[traffic] error: {e}")
            time.sleep(self.interval)

    def start(self):
        """Run the sampling loop in a background thread."""
        thread = threading.Thread(target=self.run_forever, daemon=True)
        thread.start()
        return thread
