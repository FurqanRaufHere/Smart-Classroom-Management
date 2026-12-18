"""
Week 5: turn the controller's SQLite log into the numbers for the report.

    python tests/report_metrics.py                 # whole database
    python tests/report_metrics.py --last 60       # only the last 60 minutes
    python tests/report_metrics.py --db path\\to\\other.db

It prints four tables and also saves them as Markdown in
logs/week5_report.md, ready to paste into the report:

  1. ACK latency per command (L1 / L0 / F1 / F0): count, ACK rate,
     min / mean / median / p95 / max, and how many were within 2 s (NFR2).
  2. Energy: lights and fan on-time vs. an always-on baseline, in Wh and %.
     Uses the same rule as the dashboard's History page, so the numbers match.
  3. Detection speed: YOLOv8n inference time from the readings table.
  4. Reliability: % of time the Arduino and the AI were online, and how many
     offline / recovery events were logged.

Needs only the Python standard library, so it runs without the API,
the Arduino, or Streamlit.
"""
import argparse
import json
import math
import os
import sqlite3
import statistics
import sys
from datetime import datetime, timedelta

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DEFAULT_DB = os.path.join(ROOT, "logs", "smart_classroom.db")
DEFAULT_OUT = os.path.join(ROOT, "logs", "week5_report.md")
CONFIG = os.path.join(ROOT, "controller", "config.json")

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S.%f"   # same format the controller writes
GAP_CAP_SECONDS = 5.0                       # same cap the dashboard uses
NFR2_MS = 2000                              # "change within 2 s"
COMMANDS = [("lights", "ON", "L1"), ("lights", "OFF", "L0"),
            ("fan", "ON", "F1"), ("fan", "OFF", "F0")]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def parse_ts(text):
    try:
        return datetime.strptime(text, TIMESTAMP_FORMAT)
    except (TypeError, ValueError):
        return None


def percentile(values, p):
    """p-th percentile (0-100) with linear interpolation. values must be sorted."""
    if not values:
        return None
    k = (len(values) - 1) * p / 100.0
    lo, hi = math.floor(k), math.ceil(k)
    if lo == hi:
        return float(values[lo])
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def load_watts(path=CONFIG):
    led, fan = 40.0, 75.0
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
        led = float(cfg.get("led_watts", led))
        fan = float(cfg.get("fan_watts", fan))
    except (OSError, ValueError, TypeError):
        pass
    return led, fan


def fmt(x, digits=0):
    return "-" if x is None else f"{x:.{digits}f}"


def md_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# the four measurements
# ---------------------------------------------------------------------------
def ack_latency(events):
    """events: list of (device, action, ack_received, ack_ms). One row per command."""
    rows = []
    for device, action, cmd in COMMANDS + [("all", "", "all")]:
        sent = [e for e in events
                if e[2] is not None
                and (cmd == "all" or (e[0] == device and e[1] == action))]
        ms = sorted(e[3] for e in sent if e[2] and e[3] is not None)
        within = sum(1 for m in ms if m <= NFR2_MS)
        rows.append({
            "command": cmd,
            "sent": len(sent),
            "acked": len(ms),
            "ack_rate": 100.0 * len(ms) / len(sent) if sent else None,
            "min": ms[0] if ms else None,
            "mean": statistics.mean(ms) if ms else None,
            "median": statistics.median(ms) if ms else None,
            "p95": percentile(ms, 95),
            "max": ms[-1] if ms else None,
            "within_2s": 100.0 * within / len(sent) if sent else None,
        })
    return rows


def on_seconds(times, states, cap=GAP_CAP_SECONDS):
    """Seconds a device was ON: add up gaps between readings where it was on.
    A gap longer than `cap` means the controller was stopped, so it's skipped."""
    total = 0.0
    for i in range(len(times) - 1):
        gap = (times[i + 1] - times[i]).total_seconds()
        if states[i] and 0 < gap <= cap:
            total += gap
    return total


def running_seconds(times, cap=GAP_CAP_SECONDS):
    """Seconds the controller was actually running (gaps longer than `cap` skipped)."""
    total = 0.0
    for i in range(len(times) - 1):
        gap = (times[i + 1] - times[i]).total_seconds()
        if 0 < gap <= cap:
            total += gap
    return total


def energy(readings, led_w, fan_w):
    """readings: list of dicts with ts, light_state, fan_state, occupied."""
    times = [r["ts"] for r in readings]
    span = (times[-1] - times[0]).total_seconds() if len(times) > 1 else 0.0
    run = running_seconds(times)
    light = on_seconds(times, [r["light_state"] for r in readings])
    fan = on_seconds(times, [r["fan_state"] for r in readings])
    occ = on_seconds(times, [r["occupied"] for r in readings])

    # Baseline 1 (same as the dashboard): always on for the whole span shown.
    base_wh = (led_w + fan_w) * span / 3600.0
    used_wh = (led_w * light + fan_w * fan) / 3600.0
    # Baseline 2 (stricter): always on only while the controller was running,
    # so time with the controller stopped doesn't inflate the savings.
    base_run_wh = (led_w + fan_w) * run / 3600.0
    return {
        "span_s": span, "running_s": run, "occupied_s": occ,
        "light_s": light, "fan_s": fan,
        "used_wh": used_wh,
        "baseline_wh": base_wh,
        "saved_wh": max(0.0, base_wh - used_wh),
        "saved_pct": 100.0 * (base_wh - used_wh) / base_wh if base_wh else None,
        "baseline_running_wh": base_run_wh,
        "saved_running_wh": max(0.0, base_run_wh - used_wh),
        "saved_running_pct": (100.0 * (base_run_wh - used_wh) / base_run_wh
                              if base_run_wh else None),
    }


def inference(readings):
    ms = sorted(r["inference_ms"] for r in readings if r["inference_ms"] is not None)
    return {
        "n": len(ms),
        "mean": statistics.mean(ms) if ms else None,
        "median": statistics.median(ms) if ms else None,
        "p95": percentile(ms, 95),
        "max": ms[-1] if ms else None,
    }


def reliability(readings, events):
    n = len(readings)
    pct = lambda key: 100.0 * sum(1 for r in readings if r[key]) / n if n else None  # noqa: E731
    count = lambda dev, act: sum(1 for e in events if e[0] == dev and e[1] == act)  # noqa: E731
    return {
        "arduino_online_pct": pct("arduino_online"),
        "ai_online_pct": pct("ai_online"),
        "arduino_offline": count("arduino", "offline"),
        "ai_offline": count("ai", "offline"),
        "temp_lost": count("sensor", "temp-lost"),
    }


# ---------------------------------------------------------------------------
# reading the database + building the report
# ---------------------------------------------------------------------------
def load(db, last_minutes=None):
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        where, params = "", ()
        if last_minutes:
            cutoff = (datetime.now() - timedelta(minutes=last_minutes)).strftime(TIMESTAMP_FORMAT)
            where, params = "WHERE timestamp >= ?", (cutoff,)
        cur = conn.execute(
            f"SELECT timestamp, light_state, fan_state, occupied, arduino_online, "
            f"ai_online, inference_ms FROM readings {where} ORDER BY id", params)
        readings = []
        for ts, light, fan, occ, ard, ai, inf in cur:
            t = parse_ts(ts)
            if t is None:
                continue
            readings.append({"ts": t, "light_state": bool(light), "fan_state": bool(fan),
                             "occupied": bool(occ), "arduino_online": bool(ard),
                             "ai_online": bool(ai), "inference_ms": inf})
        events = conn.execute(
            f"SELECT device, action, ack_received, ack_ms FROM events {where} ORDER BY id",
            params).fetchall()
    finally:
        conn.close()
    return readings, events


def build_report(readings, events, led_w, fan_w, source=""):
    acks = ack_latency(events)
    en = energy(readings, led_w, fan_w)
    inf = inference(readings)
    rel = reliability(readings, events)
    first = readings[0]["ts"].strftime("%Y-%m-%d %H:%M") if readings else "-"
    last = readings[-1]["ts"].strftime("%Y-%m-%d %H:%M") if readings else "-"

    out = ["# Smart Classroom: Week 5 measurements", "",
           f"Data: {len(readings)} readings and {len(events)} events, {first} to {last}."]
    if source:
        out.append(f"Source: `{source}`")

    out += ["", "## 1. Command ACK latency (NFR2: change within 2 s)", "",
            md_table(["Command", "Sent", "ACKed", "ACK rate", "Min ms", "Mean ms",
                      "Median ms", "p95 ms", "Max ms", "Within 2 s"],
                     [[a["command"], a["sent"], a["acked"], fmt(a["ack_rate"], 1) + " %",
                       fmt(a["min"]), fmt(a["mean"]), fmt(a["median"]), fmt(a["p95"]),
                       fmt(a["max"]), fmt(a["within_2s"], 1) + " %"] for a in acks])]

    out += ["", "## 2. Energy", "",
            md_table(["", "Minutes", "Wh"],
                     [["Logged span", fmt(en["span_s"] / 60, 1), "-"],
                      ["Controller running", fmt(en["running_s"] / 60, 1), "-"],
                      ["Room occupied", fmt(en["occupied_s"] / 60, 1), "-"],
                      [f"Lights on ({led_w:.0f} W)", fmt(en["light_s"] / 60, 1),
                       fmt(led_w * en["light_s"] / 3600, 2)],
                      [f"Fan on ({fan_w:.0f} W)", fmt(en["fan_s"] / 60, 1),
                       fmt(fan_w * en["fan_s"] / 3600, 2)],
                      ["**Used by Smart Classroom**", "", fmt(en["used_wh"], 2)]]),
            "",
            md_table(["Baseline", "Baseline Wh", "Saved Wh", "Saved %"],
                     [["Always on, whole span (dashboard)", fmt(en["baseline_wh"], 2),
                       fmt(en["saved_wh"], 2), fmt(en["saved_pct"], 1) + " %"],
                      ["Always on, only while controller ran", fmt(en["baseline_running_wh"], 2),
                       fmt(en["saved_running_wh"], 2), fmt(en["saved_running_pct"], 1) + " %"]])]

    out += ["", "## 3. Person detection speed (YOLOv8n)", "",
            md_table(["Frames", "Mean ms", "Median ms", "p95 ms", "Max ms"],
                     [[inf["n"], fmt(inf["mean"]), fmt(inf["median"]),
                       fmt(inf["p95"]), fmt(inf["max"])]])]

    out += ["", "## 4. Reliability", "",
            md_table(["Arduino online", "AI online", "Arduino offline events",
                      "AI offline events", "Temperature-lost events"],
                     [[fmt(rel["arduino_online_pct"], 1) + " %",
                       fmt(rel["ai_online_pct"], 1) + " %",
                       rel["arduino_offline"], rel["ai_offline"], rel["temp_lost"]]])]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Week 5 report numbers from the SQLite log.")
    ap.add_argument("--db", default=os.environ.get("SMART_CLASSROOM_DB", DEFAULT_DB))
    ap.add_argument("--last", type=float, metavar="MINUTES",
                    help="only use the last N minutes of data")
    ap.add_argument("--out", default=DEFAULT_OUT, help="where to save the Markdown report")
    args = ap.parse_args(argv)

    if not os.path.exists(args.db):
        sys.exit(f"No database at {os.path.abspath(args.db)}. Run the controller first.")
    readings, events = load(args.db, args.last)
    if not readings:
        sys.exit("No readings in that time range.")

    led_w, fan_w = load_watts()
    report = build_report(readings, events, led_w, fan_w, os.path.basename(args.db))
    print(report)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"Saved to {os.path.abspath(args.out)}")


if __name__ == "__main__":
    main()