"""
Print the latest rows from the controller's SQLite database.

    python tests/show_db.py          # last 10 readings + last 10 events
    python tests/show_db.py 30       # last 30 of each
"""
import os
import sqlite3
import sys

DB = os.path.join(os.path.dirname(__file__), "..", "logs", "smart_classroom.db")
n = int(sys.argv[1]) if len(sys.argv) > 1 else 10

if not os.path.exists(DB):
    sys.exit(f"No database yet at {os.path.abspath(DB)}. Run the controller first.")

conn = sqlite3.connect(DB)
total = conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
print(f"readings: {total} rows in total. Latest {n}:")
print("time                     people  ldr   temp  hum  light fan  reason")
for row in reversed(conn.execute(
        "SELECT timestamp, person_count, ldr, temperature, humidity, light_state, fan_state, reason "
        "FROM readings ORDER BY id DESC LIMIT ?", (n,)).fetchall()):
    ts, people, ldr, temp, hum, light, fan, reason = row
    print(f"{ts}  {str(people):>6}  {str(ldr):>4}  {str(temp):>5} {str(hum):>4}  "
          f"{'ON ' if light else 'off'}   {'ON ' if fan else 'off'}  {reason}")

print(f"\nevents (latest {n}):")
for row in reversed(conn.execute(
        "SELECT timestamp, device, action, ack_received, ack_ms, reason "
        "FROM events ORDER BY id DESC LIMIT ?", (n,)).fetchall()):
    ts, device, action, ack, ms, reason = row
    ack_txt = "" if ack is None else ("ACK " + str(ms) + " ms" if ack else "NO ACK")
    print(f"{ts}  {device:<8} {action:<4} {ack_txt:<11} {reason}")
