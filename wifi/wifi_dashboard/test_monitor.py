"""Tests the join/leave logic with a fake network, no real wifi needed.

Run with:  python -m unittest test_monitor -v
"""
import os
import tempfile
import unittest

from database import Database
from monitor import DeviceMonitor
from network import Host


class FakeScanner:
    """Pretends to be a NetworkScanner. You decide who is 'on the network'."""

    def __init__(self):
        self.hosts = []

    def scan(self):
        return list(self.hosts)

    def resolve_hostname(self, ip):
        return f"host-{ip}"


class MonitorTests(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.db = Database(self.path)
        self.scanner = FakeScanner()
        self.monitor = DeviceMonitor(self.db, self.scanner, offline_after_misses=2)
        self.events = []
        self.monitor.on_event(self.events.append)

    def tearDown(self):
        os.remove(self.path)

    def kinds(self):
        return [e.kind for e in self.events]

    def test_new_device_is_recorded(self):
        self.scanner.hosts = [Host("aa:aa:aa:aa:aa:01", "192.168.1.5")]
        self.monitor.scan_once()
        self.assertEqual(self.kinds(), ["new", "joined"])
        self.assertEqual(self.db.get_devices()[0]["online"], 1)

    def test_known_device_does_not_repeat_events(self):
        self.scanner.hosts = [Host("aa:aa:aa:aa:aa:01", "192.168.1.5")]
        self.monitor.scan_once()
        self.monitor.scan_once()
        self.assertEqual(self.kinds(), ["new", "joined"])

    def test_one_missed_scan_is_not_offline(self):
        self.scanner.hosts = [Host("aa:aa:aa:aa:aa:01", "192.168.1.5")]
        self.monitor.scan_once()
        self.scanner.hosts = []
        self.monitor.scan_once()
        self.assertNotIn("left", self.kinds())
        self.assertEqual(self.db.get_devices()[0]["online"], 1)

    def test_two_missed_scans_means_left(self):
        self.scanner.hosts = [Host("aa:aa:aa:aa:aa:01", "192.168.1.5")]
        self.monitor.scan_once()
        self.scanner.hosts = []
        self.monitor.scan_once()
        self.monitor.scan_once()
        self.assertEqual(self.kinds(), ["new", "joined", "left"])
        self.assertEqual(self.db.get_devices()[0]["online"], 0)

    def test_device_comes_back(self):
        host = Host("aa:aa:aa:aa:aa:01", "192.168.1.5")
        self.scanner.hosts = [host]
        self.monitor.scan_once()
        self.scanner.hosts = []
        self.monitor.scan_once()
        self.monitor.scan_once()
        self.scanner.hosts = [host]
        self.monitor.scan_once()
        self.assertEqual(self.kinds(), ["new", "joined", "left", "joined"])

    def test_broken_listener_does_not_stop_scanning(self):
        def bad(_event):
            raise RuntimeError("boom")

        self.monitor.on_event(bad)
        self.scanner.hosts = [Host("aa:aa:aa:aa:aa:01", "192.168.1.5")]
        self.monitor.scan_once()  # must not raise
        self.assertEqual(self.kinds(), ["new", "joined"])

    def test_rename(self):
        self.scanner.hosts = [Host("aa:aa:aa:aa:aa:01", "192.168.1.5")]
        self.monitor.scan_once()
        self.db.rename("aa:aa:aa:aa:aa:01", "Mum's phone")
        self.assertEqual(self.db.get_devices()[0]["name"], "Mum's phone")


if __name__ == "__main__":
    unittest.main()