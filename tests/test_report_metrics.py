"""
Tests for tests/report_metrics.py (no hardware, no real database needed).

    python tests/test_report_metrics.py      (or: pytest tests)
"""
import os
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "controller"))
import report_metrics as rm          # noqa: E402
from database import SCHEMA          # noqa: E402

T0 = datetime(2026, 12, 18, 9, 0, 0)


def reading(sec, light=0, fan=0, occ=0, ard=1, ai=1, inf=50):
    return {"ts": T0 + timedelta(seconds=sec), "light_state": bool(light),
            "fan_state": bool(fan), "occupied": bool(occ), "arduino_online": bool(ard),
            "ai_online": bool(ai), "inference_ms": inf}


def test_percentile():
    assert rm.percentile([], 95) is None
    assert rm.percentile([10], 95) == 10
    assert rm.percentile([0, 100], 50) == 50
    assert rm.percentile(list(range(101)), 95) == 95


def test_ack_latency_per_command():
    events = [("lights", "ON", 1, 100), ("lights", "ON", 1, 300),
              ("lights", "ON", 0, None),                # no ACK
              ("fan", "OFF", 1, 2500),                  # too slow for NFR2
              ("arduino", "offline", None, None)]       # not a command: ignored
    rows = {r["command"]: r for r in rm.ack_latency(events)}
    l1 = rows["L1"]
    assert (l1["sent"], l1["acked"], l1["min"], l1["max"]) == (3, 2, 100, 300)
    assert round(l1["ack_rate"], 1) == 66.7
    assert round(l1["within_2s"], 1) == 66.7
    assert rows["F0"]["within_2s"] == 0.0
    assert rows["L0"]["sent"] == 0 and rows["L0"]["mean"] is None
    assert rows["all"]["sent"] == 4


def test_on_seconds_skips_long_gaps():
    # on for 0-3 s, then a 60 s gap (controller stopped), then on 63-65 s
    times = [T0 + timedelta(seconds=s) for s in (0, 1, 2, 3, 63, 64, 65)]
    states = [1, 1, 1, 1, 1, 1, 0]
    assert rm.on_seconds(times, states) == 5.0
    assert rm.running_seconds(times) == 5.0


def test_energy_matches_hand_calculation():
    # 100 s of readings, lights on for the first 50 s, fan never on
    rows = [reading(s, light=s < 50, occ=s < 50) for s in range(101)]
    en = rm.energy(rows, led_w=36.0, fan_w=72.0)
    assert en["span_s"] == 100 and en["light_s"] == 50 and en["fan_s"] == 0
    assert abs(en["used_wh"] - 36 * 50 / 3600) < 1e-9
    assert abs(en["baseline_wh"] - 108 * 100 / 3600) < 1e-9
    assert abs(en["saved_pct"] - (1 - 0.5 / 3) * 100) < 1e-9


def test_reliability_counts():
    rows = [reading(0), reading(1, ard=0), reading(2, ai=0), reading(3)]
    events = [("arduino", "offline", None, None), ("arduino", "online", None, None),
              ("ai", "offline", None, None), ("sensor", "temp-lost", None, None)]
    rel = rm.reliability(rows, events)
    assert rel["arduino_online_pct"] == 75.0 and rel["ai_online_pct"] == 75.0
    assert (rel["arduino_offline"], rel["ai_offline"], rel["temp_lost"]) == (1, 1, 1)


def test_end_to_end_with_real_schema():
    with tempfile.TemporaryDirectory() as tmp:
        db = os.path.join(tmp, "test.db")
        conn = sqlite3.connect(db)
        conn.executescript(SCHEMA)
        for s in range(20):
            ts = (T0 + timedelta(seconds=s)).strftime(rm.TIMESTAMP_FORMAT)
            conn.execute("INSERT INTO readings (timestamp, light_state, fan_state, occupied, "
                         "arduino_online, ai_online, inference_ms) VALUES (?,?,?,?,?,?,?)",
                         (ts, int(s < 10), 0, int(s < 10), 1, 1, 40 + s))
        conn.execute("INSERT INTO events (timestamp, device, action, ack_received, ack_ms) "
                     "VALUES (?,?,?,?,?)", (T0.strftime(rm.TIMESTAMP_FORMAT), "lights", "ON", 1, 120))
        conn.commit()
        conn.close()

        out = os.path.join(tmp, "report.md")
        rm.main(["--db", db, "--out", out])
        with open(out, encoding="utf-8") as f:
            text = f.read()
        assert "| L1 | 1 | 1 | 100.0 % | 120 |" in text
        assert "## 2. Energy" in text and "## 4. Reliability" in text


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for name, fn in tests:
        fn()
        print("PASS", name)
    print(f"\nall {len(tests)} tests passed")