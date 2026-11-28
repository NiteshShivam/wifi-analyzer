"""Database layer: the ONLY place that knows about SQL."""
import sqlite3
from contextlib import contextmanager


class Database:
    def __init__(self, path="devices.db"):
        self.path = path
        self._create_tables()

    @contextmanager
    def _session(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _create_tables(self):
        with self._session() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS devices (
                    mac        TEXT PRIMARY KEY,
                    ip         TEXT,
                    hostname   TEXT,
                    name       TEXT,
                    first_seen REAL,
                    last_seen  REAL,
                    online     INTEGER DEFAULT 0,
                    misses     INTEGER DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS events (
                    id    INTEGER PRIMARY KEY AUTOINCREMENT,
                    mac   TEXT,
                    event TEXT,
                    ts    REAL
                );
                """
            )

    # ---------- reading ----------

    def get_devices(self):
        with self._session() as c:
            rows = c.execute(
                "SELECT mac, ip, hostname, name, first_seen, last_seen, online "
                "FROM devices ORDER BY online DESC, name IS NULL, name, ip"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_device(self, mac):
        with self._session() as c:
            row = c.execute("SELECT * FROM devices WHERE mac=?", (mac,)).fetchone()
        return dict(row) if row else None

    def get_device_map(self):
        """All devices as {mac: device_dict}."""
        with self._session() as c:
            return {r["mac"]: dict(r) for r in c.execute("SELECT * FROM devices")}

    def get_events(self, limit=50):
        with self._session() as c:
            rows = c.execute(
                "SELECT e.ts, e.event, e.mac, d.name, d.hostname FROM events e "
                "LEFT JOIN devices d ON d.mac = e.mac ORDER BY e.id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {"ts": r["ts"], "event": r["event"], "label": r["name"] or r["hostname"] or r["mac"]}
            for r in rows
        ]

    # ---------- writing ----------

    def add_device(self, mac, ip, hostname, now):
        with self._session() as c:
            c.execute(
                "INSERT INTO devices (mac, ip, hostname, first_seen, last_seen, online, misses) "
                "VALUES (?, ?, ?, ?, ?, 1, 0)",
                (mac, ip, hostname, now, now),
            )

    def mark_seen(self, mac, ip, hostname, now):
        with self._session() as c:
            c.execute(
                "UPDATE devices SET ip=?, hostname=?, last_seen=?, online=1, misses=0 WHERE mac=?",
                (ip, hostname, now, mac),
            )

    def set_misses(self, mac, misses):
        with self._session() as c:
            c.execute("UPDATE devices SET misses=? WHERE mac=?", (misses, mac))

    def mark_offline(self, mac, misses):
        with self._session() as c:
            c.execute("UPDATE devices SET online=0, misses=? WHERE mac=?", (misses, mac))

    def rename(self, mac, name):
        with self._session() as c:
            c.execute("UPDATE devices SET name=? WHERE mac=?", (name or None, mac))

    def add_event(self, mac, event, ts):
        with self._session() as c:
            c.execute("INSERT INTO events (mac, event, ts) VALUES (?, ?, ?)", (mac, event, ts))