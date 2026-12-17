"""
Smart Classroom dashboard (Streamlit + Plotly).

A read-only window onto the controller's database. It NEVER writes to the
database: the controller owns it (WAL mode), and this app only opens it
read-only and runs SELECTs. That way the dashboard can never slow the
controller down or corrupt a reading.

Run it from the project folder:

    streamlit run dashboard\\app.py

Then a browser tab opens at http://localhost:8501 .

The page has two sections, chosen in the left sidebar:
  * "Live monitor"  - the newest reading, refreshing itself every 2 seconds.
  * "History"       - charts, analytics and CSV downloads over a time range.
"""
import json
import os
import sqlite3
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------------------------
# Where is the database?
# ---------------------------------------------------------------------------
# This file lives in   <project>/dashboard/app.py
# The database lives in <project>/logs/smart_classroom.db
# so we walk one folder up from here to find the project root.
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(HERE)
DEFAULT_DB = os.path.join(PROJECT_ROOT, "logs", "smart_classroom.db")

# How old the newest reading may be before we warn that the controller
# looks like it has stopped.
STALE_WARN_SECONDS = 5

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S.%f"   # e.g. 2026-12-14 00:05:48.709


def db_path():
    """Database path. Can be overridden with the SMART_CLASSROOM_DB env var."""
    return os.environ.get("SMART_CLASSROOM_DB", DEFAULT_DB)


def connect_readonly(path):
    """
    Open the SQLite database READ-ONLY.

    We first try a true read-only connection (mode=ro). If the operating
    system refuses that (can happen with WAL files on some setups), we fall
    back to a normal connection but still only ever run SELECTs, so we never
    change anything.
    """
    try:
        uri = _as_uri(path) + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=1.0, check_same_thread=False)
    except sqlite3.OperationalError:
        conn = sqlite3.connect(path, timeout=1.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    # Don't block the controller: give up quickly if the file is momentarily busy.
    conn.execute("PRAGMA busy_timeout=800")
    return conn


def _as_uri(path):
    """Turn a Windows path into a file: URI, e.g. file:///E:/.../db ."""
    p = os.path.abspath(path).replace("\\", "/")
    if not p.startswith("/"):
        p = "/" + p            # drive letter paths need a leading slash
    return "file://" + p


def fetch_latest_reading():
    """Return the newest row of `readings` as a dict, or None if empty/missing."""
    path = db_path()
    if not os.path.exists(path):
        return None
    try:
        conn = connect_readonly(path)
        try:
            row = conn.execute(
                "SELECT * FROM readings ORDER BY id DESC LIMIT 1"
            ).fetchone()
        finally:
            conn.close()
    except sqlite3.Error:
        return None
    return dict(row) if row else None


def reading_age_seconds(row):
    """How many seconds ago the newest reading was written (None if unknown)."""
    try:
        ts = datetime.strptime(row["timestamp"], TIMESTAMP_FORMAT)
    except (ValueError, KeyError, TypeError):
        return None
    age = (datetime.now() - ts).total_seconds()
    return max(0.0, age)


# ---------------------------------------------------------------------------
# history data access (used by the History page)
# ---------------------------------------------------------------------------
CONTROLLER_CONFIG = os.path.join(PROJECT_ROOT, "controller", "config.json")
DEFAULT_LED_WATTS = 40.0
DEFAULT_FAN_WATTS = 75.0

# The time ranges offered by the picker. None means "no time filter" (all rows).
RANGES = {
    "Last 15 minutes": timedelta(minutes=15),
    "Last 1 hour": timedelta(hours=1),
    "Last 24 hours": timedelta(hours=24),
    "All": None,
}


def load_controller_config():
    """Read controller/config.json as a dict (empty dict if missing/unreadable)."""
    try:
        with open(CONTROLLER_CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, json.JSONDecodeError):
        return {}


def load_watts():
    """led_watts / fan_watts from controller/config.json (with defaults)."""
    cfg = load_controller_config()
    try:
        led = float(cfg.get("led_watts", DEFAULT_LED_WATTS))
    except (ValueError, TypeError):
        led = DEFAULT_LED_WATTS
    try:
        fan = float(cfg.get("fan_watts", DEFAULT_FAN_WATTS))
    except (ValueError, TypeError):
        fan = DEFAULT_FAN_WATTS
    return led, fan


def read_df(table, where="", params=()):
    """
    Read a whole table (optionally filtered) into a pandas DataFrame, read-only.

    Returns None if the database or table is missing, so callers can show a
    friendly message instead of crashing.
    """
    path = db_path()
    if not os.path.exists(path):
        return None
    try:
        conn = connect_readonly(path)
        try:
            query = f"SELECT * FROM {table} {where} ORDER BY id"
            df = pd.read_sql_query(query, conn, params=params)
        finally:
            conn.close()
    except Exception:          # missing table, locked file, bad SQL, etc.
        return None
    return df


def on_seconds(df, col, cap=5.0):
    """
    Total seconds a device (light_state / fan_state) was ON.

    We add up the gaps between consecutive readings where the device was on.
    A gap longer than `cap` seconds means the controller was stopped, so we
    don't count that as "on" time.
    """
    if len(df) < 2:
        return 0.0
    ts = df["ts"].to_numpy(dtype="datetime64[ns]")
    state = df[col].fillna(0).to_numpy()
    gaps = (ts[1:] - ts[:-1]) / np.timedelta64(1, "s")
    on = state[:-1].astype(bool) & (gaps > 0) & (gaps <= cap)
    return float(gaps[on].sum())


def on_intervals(df, col, limit=400):
    """List of (start, end) datetimes where the device was continuously ON."""
    state = df[col].fillna(0).astype(int).to_numpy()
    ts = df["ts"].to_numpy()
    intervals, start = [], None
    for i, v in enumerate(state):
        if v and start is None:
            start = ts[i]
        elif not v and start is not None:
            intervals.append((start, ts[i]))
            start = None
    if start is not None:
        intervals.append((start, ts[-1]))
    return intervals[:limit]


# ---------------------------------------------------------------------------
# small formatting helpers
# ---------------------------------------------------------------------------
def num(value, suffix="", digits=None):
    """Format a number, or a dash when it is missing (None)."""
    if value is None:
        return "–"
    if digits is not None:
        return f"{value:.{digits}f}{suffix}"
    return f"{value}{suffix}"


def badge(text, color):
    """A coloured pill-shaped label (used for ON/OFF and online/offline)."""
    return (
        f"<span style='background:{color};color:white;padding:4px 14px;"
        f"border-radius:14px;font-weight:700;font-size:0.95rem;'>{text}</span>"
    )


GREEN = "#1a9641"
RED = "#d7191c"
GREY = "#6c757d"


# ---------------------------------------------------------------------------
# the live page
# ---------------------------------------------------------------------------
def render_live():
    row = fetch_latest_reading()

    if row is None:
        st.warning(
            "No readings found yet.\n\n"
            "Start the controller (`cd controller` then `python main.py`) and "
            "this page will fill in within a couple of seconds."
        )
        st.caption(f"Looking in: {db_path()}")
        return

    age = reading_age_seconds(row)
    stale = age is not None and age > STALE_WARN_SECONDS

    light_on = bool(row.get("light_state"))
    fan_on = bool(row.get("fan_state"))
    occupied = bool(row.get("occupied"))

    # --- controller-stopped warning -------------------------------------
    if stale:
        st.error(
            f"⚠️ The newest reading is **{age:.0f} seconds old**. "
            "The controller does not look like it is running "
            "(it should write a new reading every second)."
        )

    # --- online / offline status strip ----------------------------------
    # When the data is stale we can't trust the online flags (they are only
    # as fresh as the last reading), so we show grey UNKNOWN instead.
    def status_pill(name, is_online):
        if stale:
            return f"**{name}** " + badge("UNKNOWN", GREY)
        if is_online:
            return f"**{name}** " + badge("ONLINE", GREEN)
        return f"**{name}** " + badge("OFFLINE", RED)

    c1, c2 = st.columns(2)
    c1.markdown(status_pill("Arduino", bool(row.get("arduino_online"))), unsafe_allow_html=True)
    c2.markdown(status_pill("AI service", bool(row.get("ai_online"))), unsafe_allow_html=True)

    st.divider()

    # --- current sensor readings ----------------------------------------
    st.subheader("Current readings")
    s1, s2, s3 = st.columns(3)
    s1.metric("Light (raw LDR)", num(row.get("ldr")))
    s2.metric("Temperature", num(row.get("temperature"), " °C", digits=1))
    s3.metric("Humidity", num(row.get("humidity"), " %", digits=0))

    # The rule uses an "effective" LDR: while the lights are on they shine on
    # the sensor, so the controller subtracts ldr_led_compensation first.
    raw_ldr = row.get("ldr")
    comp = load_controller_config().get("ldr_led_compensation", 0) or 0
    if raw_ldr is None:
        st.caption("LDR used by the rule: – (no reading)")
    elif light_on and comp:
        st.caption(
            f"LDR used by the rule: **{raw_ldr - comp}**  =  raw {raw_ldr} − {comp} "
            f"(the lights are ON, so their glow on the sensor is subtracted)"
        )
    else:
        st.caption(
            f"LDR used by the rule: **{raw_ldr}** (same as raw — "
            "nothing subtracted while the lights are off)"
        )

    # --- AI output ------------------------------------------------------
    st.subheader("AI detection")
    a1, a2, a3 = st.columns(3)
    a1.metric("People in view", num(row.get("person_count")))
    conf = row.get("max_confidence")
    a2.metric("Max confidence", num(conf * 100 if conf is not None else None, " %", digits=0))
    a3.metric("Inference time", num(row.get("inference_ms"), " ms"))

    # --- device status --------------------------------------------------
    st.subheader("Devices")
    d1, d2 = st.columns(2)
    d1.markdown(
        "💡 **Lights** &nbsp; " + badge("ON", GREEN) if light_on
        else "💡 **Lights** &nbsp; " + badge("OFF", GREY),
        unsafe_allow_html=True,
    )
    d2.markdown(
        "🌀 **Fan** &nbsp; " + badge("ON", GREEN) if fan_on
        else "🌀 **Fan** &nbsp; " + badge("OFF", GREY),
        unsafe_allow_html=True,
    )

    # --- the decision and why -------------------------------------------
    st.subheader("Decision")
    decision = f"Lights {'ON' if light_on else 'OFF'} · Fan {'ON' if fan_on else 'OFF'}"
    st.markdown(f"### {decision}")
    st.info(row.get("reason") or "No reason recorded for this reading.")

    # --- footer ---------------------------------------------------------
    st.caption(
        f"Room: {'OCCUPIED' if occupied else 'empty'}   ·   "
        f"reading #{row.get('id')}   ·   "
        f"written {row.get('timestamp')}   ·   "
        f"{'' if age is None else f'{age:.1f} s ago'}"
    )


# ---------------------------------------------------------------------------
# the history page
# ---------------------------------------------------------------------------
def render_history():
    # --- time-range picker ----------------------------------------------
    label = st.radio("Time range", list(RANGES), index=1, horizontal=True)
    delta = RANGES[label]
    if delta is None:
        where, params = "", ()
    else:
        cutoff = (datetime.now() - delta).strftime(TIMESTAMP_FORMAT)
        where, params = "WHERE timestamp >= ?", (cutoff,)

    readings = read_df("readings", where, params)
    events = read_df("events", where, params)

    # --- missing / empty database --------------------------------------
    if readings is None:
        st.warning(
            "Database not found yet. Run the controller at least once to create it."
        )
        st.caption(f"Looking in: {db_path()}")
        return
    if readings.empty:
        st.info(
            f"No readings in the selected range (**{label}**). "
            "Pick a wider range, or run the controller to collect data."
        )
        return

    readings["ts"] = pd.to_datetime(readings["timestamp"], errors="coerce")
    readings = readings.dropna(subset=["ts"])
    if events is None:
        events = pd.DataFrame(columns=["timestamp", "device", "action", "reason", "ack_ms"])

    # --- summary numbers ------------------------------------------------
    st.subheader("Summary")
    led_w, fan_w = load_watts()
    total = len(readings)
    occ_pct = 100.0 * readings["occupied"].fillna(0).astype(bool).sum() / total
    light_sec = on_seconds(readings, "light_state")
    fan_sec = on_seconds(readings, "fan_state")
    span_sec = (readings["ts"].iloc[-1] - readings["ts"].iloc[0]).total_seconds()
    span_sec = max(span_sec, 0.0)

    # Always-on baseline: lights + fan run for the WHOLE period shown.
    # Saved energy = (baseline on-time − actual on-time) × wattage.
    saved_wh = (led_w * max(0.0, span_sec - light_sec)
                + fan_w * max(0.0, span_sec - fan_sec)) / 3600.0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Time occupied", f"{occ_pct:.0f} %")
    m2.metric("Lights on", f"{light_sec / 60:.1f} min")
    m3.metric("Fan on", f"{fan_sec / 60:.1f} min")
    m4.metric("Energy saved", f"{saved_wh:.1f} Wh")
    st.caption(
        f"Assumption: an always-on system would run the lights and fan for the "
        f"entire {span_sec / 60:.1f} min shown. Savings = that baseline minus the "
        f"measured on-time, at **{led_w:.0f} W** lights and **{fan_w:.0f} W** fan "
        f"(set `led_watts` / `fan_watts` in controller/config.json)."
    )

    st.divider()

    # --- chart A: LDR + temperature, shaded where devices were ON -------
    st.subheader("Light & temperature over time")
    figA = go.Figure()
    figA.add_trace(go.Scatter(x=readings["ts"], y=readings["ldr"],
                              name="LDR (0–1023)", line=dict(color="#2c7fb8")))
    figA.add_trace(go.Scatter(x=readings["ts"], y=readings["temperature"],
                              name="Temp (°C)", yaxis="y2", line=dict(color="#e6550d")))
    for start, end in on_intervals(readings, "light_state"):
        figA.add_vrect(x0=start, x1=end, fillcolor="#f1c40f", opacity=0.15,
                       line_width=0, layer="below")
    for start, end in on_intervals(readings, "fan_state"):
        figA.add_vrect(x0=start, x1=end, fillcolor="#1a9641", opacity=0.12,
                       line_width=0, layer="below")
    figA.update_layout(
        height=360, margin=dict(l=10, r=10, t=10, b=10),
        legend=dict(orientation="h", y=1.1),
        xaxis=dict(title=None),
        yaxis=dict(title="LDR"),
        yaxis2=dict(title="°C", overlaying="y", side="right"),
    )
    st.plotly_chart(figA, use_container_width=True)
    st.caption("Yellow band = lights ON, green band = fan ON.")

    # --- chart B: people + occupied -------------------------------------
    st.subheader("Occupancy over time")
    figB = go.Figure()
    figB.add_trace(go.Scatter(x=readings["ts"], y=readings["person_count"],
                              name="People in view", line_shape="hv",
                              line=dict(color="#762a83"), connectgaps=False))
    for start, end in on_intervals(readings, "occupied"):
        figB.add_vrect(x0=start, x1=end, fillcolor="#31a354", opacity=0.13,
                       line_width=0, layer="below")
    figB.update_layout(
        height=320, margin=dict(l=10, r=10, t=10, b=10),
        legend=dict(orientation="h", y=1.1),
        yaxis=dict(title="people", rangemode="tozero"),
    )
    st.plotly_chart(figB, use_container_width=True)
    st.caption("Green band = room counted as OCCUPIED.")

    st.divider()

    # --- recent events + average ACK latency ----------------------------
    st.subheader("Recent events")
    if events.empty:
        st.info("No events in this range.")
    else:
        ev = events.copy()
        ev["command"] = ev["device"].astype(str) + " " + ev["action"].astype(str)
        if "ack_ms" in ev.columns and ev["ack_ms"].notna().any():
            avg_ack = ev["ack_ms"].dropna().mean()
            st.metric("Average ACK latency", f"{avg_ack:.0f} ms")
        show = ev[["timestamp", "command", "reason", "ack_ms"]].tail(50).iloc[::-1]
        st.dataframe(show, use_container_width=True, hide_index=True)

    # --- CSV downloads --------------------------------------------------
    st.subheader("Download logs (selected range)")
    safe = label.lower().replace(" ", "_")
    readings_csv = readings.drop(columns=["ts"]).to_csv(index=False).encode("utf-8")
    events_csv = events.to_csv(index=False).encode("utf-8")
    cL, cR = st.columns(2)
    cL.download_button("⬇ Readings CSV", readings_csv,
                       file_name=f"readings_{safe}.csv", mime="text/csv",
                       use_container_width=True)
    cR.download_button("⬇ Events CSV", events_csv,
                       file_name=f"events_{safe}.csv", mime="text/csv",
                       use_container_width=True)


# ---------------------------------------------------------------------------
# page setup + navigation
# ---------------------------------------------------------------------------
def main():
    st.set_page_config(page_title="Smart Classroom", page_icon="🏫", layout="wide")
    st.title("🏫 Smart Classroom dashboard")

    page = st.sidebar.radio("Page", ["Live monitor", "History"])
    st.sidebar.caption("Reading the database read-only.")
    st.sidebar.caption(f"DB: {db_path()}")

    if page == "Live monitor":
        st.caption("Live view — refreshes by itself every 2 seconds.")
        # st.fragment with run_every reruns ONLY this block on a timer,
        # so the whole page does not flicker.
        live_fragment()
    else:
        st.caption("History — charts, analytics and CSV downloads.")
        render_history()


@st.fragment(run_every=2.0)
def live_fragment():
    render_live()


# Streamlit runs this file top-to-bottom on every refresh, so we just call
# main() here. (It also works with `python -m streamlit run`.)
main()
