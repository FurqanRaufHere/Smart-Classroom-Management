"""SQLite logging: one row per second in `readings`, one row per command in `events`."""
import os
import sqlite3
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp       TEXT NOT NULL,
    person_count    INTEGER,
    max_confidence  REAL,
    ldr             INTEGER,
    temperature     REAL,
    humidity        REAL,
    light_state     INTEGER,
    fan_state       INTEGER,
    occupied        INTEGER,
    arduino_online  INTEGER,
    ai_online       INTEGER,
    inference_ms    INTEGER,
    reason          TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp     TEXT NOT NULL,
    device        TEXT NOT NULL,
    action        TEXT NOT NULL,
    reason        TEXT,
    ack_received  INTEGER,
    ack_ms        INTEGER
);
"""


def now_str():
    return datetime.now().isoformat(sep=" ", timespec="milliseconds")


class Database:
    def __init__(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = path
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")   # lets the dashboard read while we write
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def log_reading(self, r):
        self.conn.execute(
            """INSERT INTO readings (timestamp, person_count, max_confidence, ldr, temperature,
               humidity, light_state, fan_state, occupied, arduino_online, ai_online,
               inference_ms, reason)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (now_str(), r["person_count"], r["max_confidence"], r["ldr"], r["temperature"],
             r["humidity"], int(r["light_state"]), int(r["fan_state"]), int(r["occupied"]),
             int(r["arduino_online"]), int(r["ai_online"]), r["inference_ms"], r["reason"]))
        self.conn.commit()

    def log_event(self, device, action, reason, ack_received=None, ack_ms=None):
        self.conn.execute(
            "INSERT INTO events (timestamp, device, action, reason, ack_received, ack_ms) "
            "VALUES (?,?,?,?,?,?)",
            (now_str(), device, action, reason,
             None if ack_received is None else int(ack_received), ack_ms))
        self.conn.commit()

    def close(self):
        self.conn.close()
