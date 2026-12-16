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
  * "History"       - charts and downloads over a time range (added in Week 4, part 2).
"""
import os
import sqlite3
from datetime import datetime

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

    # --- controller-stopped warning -------------------------------------
    if age is not None and age > STALE_WARN_SECONDS:
        st.error(
            f"⚠️ The newest reading is **{age:.0f} seconds old**. "
            "The controller does not look like it is running "
            "(it should write a new reading every second)."
        )

    # --- online / offline status strip ----------------------------------
    arduino_online = bool(row.get("arduino_online"))
    ai_online = bool(row.get("ai_online"))
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            "**Arduino** " + badge("ONLINE", GREEN) if arduino_online
            else "**Arduino** " + badge("OFFLINE", RED),
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            "**AI service** " + badge("ONLINE", GREEN) if ai_online
            else "**AI service** " + badge("OFFLINE", RED),
            unsafe_allow_html=True,
        )

    st.divider()

    # --- current sensor readings ----------------------------------------
    st.subheader("Current readings")
    s1, s2, s3 = st.columns(3)
    s1.metric("Light (LDR)", num(row.get("ldr")))
    s2.metric("Temperature", num(row.get("temperature"), " °C", digits=1))
    s3.metric("Humidity", num(row.get("humidity"), " %", digits=0))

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
    light_on = bool(row.get("light_state"))
    fan_on = bool(row.get("fan_state"))
    with d1:
        st.markdown(
            "💡 **Lights** &nbsp; " + badge("ON", GREEN) if light_on
            else "💡 **Lights** &nbsp; " + badge("OFF", GREY),
            unsafe_allow_html=True,
        )
    with d2:
        st.markdown(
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
    occupied = bool(row.get("occupied"))
    st.caption(
        f"Room: {'OCCUPIED' if occupied else 'empty'}   ·   "
        f"reading #{row.get('id')}   ·   "
        f"written {row.get('timestamp')}   ·   "
        f"{'' if age is None else f'{age:.1f} s ago'}"
    )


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
        st.subheader("History")
        st.info("The History section is added in Week 4, part 2.")


@st.fragment(run_every=2.0)
def live_fragment():
    render_live()


# Streamlit runs this file top-to-bottom on every refresh, so we just call
# main() here. (It also works with `python -m streamlit run`.)
main()
