"""Tests the speed calculation with fake counters, no real traffic needed.

Run with:  python -m unittest test_traffic -v
"""
import unittest

from traffic import TrafficMonitor


class TrafficTests(unittest.TestCase):
    def make(self, readings):
        """A monitor whose counters return the given (received, sent) values one by one."""
        monitor = TrafficMonitor(interval=2, history_seconds=20)
        values = iter(readings)
        monitor._read = lambda: next(values)
        return monitor

    def test_first_sample_has_no_speed_yet(self):
        m = self.make([(1000, 500)])
        m.sample(now=100)
        self.assertEqual(m.snapshot()["samples"], [])

    def test_speed_is_bytes_per_second(self):
        m = self.make([(0, 0), (4000, 1000)])
        m.sample(now=100)
        m.sample(now=102)  # 2 seconds later
        sample = m.snapshot()["samples"][0]
        self.assertEqual(sample["down"], 2000)  # 4000 bytes / 2 s
        self.assertEqual(sample["up"], 500)     # 1000 bytes / 2 s

    def test_totals_since_start(self):
        m = self.make([(100, 50), (400, 80), (900, 90)])
        for t in (0, 2, 4):
            m.sample(now=t)
        snap = m.snapshot()
        self.assertEqual(snap["total_down"], 800)
        self.assertEqual(snap["total_up"], 40)

    def test_counter_reset_never_gives_negative_speed(self):
        m = self.make([(5000, 5000), (100, 100)])  # counters went DOWN (adapter restarted)
        m.sample(now=0)
        m.sample(now=2)
        sample = m.snapshot()["samples"][0]
        self.assertEqual(sample["down"], 0)
        self.assertEqual(sample["up"], 0)

    def test_history_is_limited(self):
        m = self.make([(i * 100, 0) for i in range(30)])  # history_seconds=20, interval=2 -> max 10
        for i in range(30):
            m.sample(now=i * 2)
        self.assertEqual(len(m.snapshot()["samples"]), 10)


if __name__ == "__main__":
    unittest.main()
