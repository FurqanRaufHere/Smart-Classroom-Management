"""
Tests for the reliability logic that does not need the Arduino plugged in.

    python tests/test_reliability.py      (or: pytest tests)

These check the parts of controller/arduino_link.py that we can run without
real hardware: keeping the last valid sensor value, and the temperature
"freshness" rule used for the fan's safe state.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "controller"))
from arduino_link import ArduinoLink     # noqa: E402


def make_link():
    # __init__ does not open the serial port (that happens in start()/_run),
    # so we can create one and poke at its logic directly.
    return ArduinoLink(port="COM-TEST", baud=9600, log=lambda *_: None)


def test_accept_keeps_last_valid_value_when_null():
    link = make_link()
    link._accept("temp", 24.0, -10, 60)          # good reading
    assert link.temp == 24.0
    link._accept("temp", None, -10, 60)          # DHT11 returned null
    assert link.temp == 24.0                     # last good value kept
    link._accept("temp", 999, -10, 60)           # out of range
    assert link.temp == 24.0


def test_accept_counts_invalid_streak():
    link = make_link()
    link._accept("temp", 24.0, -10, 60)
    assert link.invalid_streak["temp"] == 0
    for _ in range(3):
        link._accept("temp", None, -10, 60)
    assert link.invalid_streak["temp"] == 3      # 3 bad in a row


def test_fresh_temp_none_when_never_received():
    link = make_link()
    assert link.fresh_temp(timeout=30, now=1000) is None


def test_fresh_temp_value_while_recent():
    link = make_link()
    link.temp = 26.0
    link.last_valid["temp"] = 1000.0
    assert link.fresh_temp(timeout=30, now=1020) == 26.0     # 20 s old: still fresh


def test_fresh_temp_none_after_timeout():
    link = make_link()
    link.temp = 26.0
    link.last_valid["temp"] = 1000.0
    assert link.fresh_temp(timeout=30, now=1041) is None     # 41 s old: too stale


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"\nall {len(tests)} tests passed")
