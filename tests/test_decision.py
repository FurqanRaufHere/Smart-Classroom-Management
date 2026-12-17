"""
Tests for the fusion rule (no hardware needed).

    python tests/test_decision.py      (or: pytest tests)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "controller"))
from config import DEFAULTS          # noqa: E402
from decision import FusionLogic     # noqa: E402

DARK, BRIGHT, MIDDLE = 300, 600, 420
HOT, COOL = 29.0, 25.0


def make():
    # Pin the thresholds these tests assume, so they don't depend on whatever
    # DEFAULTS happen to be set to for home testing (dark<400/bright>450,
    # hot>=28/cool<27). DARK/BRIGHT/HOT/COOL above are chosen to match.
    cfg = dict(DEFAULTS)
    cfg.update(ldr_dark_below=400, ldr_bright_above=450,
               temp_hot_at=28.0, temp_cool_below=27.0)
    return FusionLogic(cfg)


def run(logic, t, people, ldr, temp, lights_on=False):
    return logic.decide(t, people, ldr, temp, lights_on)


def test_empty_room_stays_off():
    lg = make()
    for t in range(5):
        lights, fan, _ = run(lg, t, 0, DARK, HOT)
        assert not lights and not fan


def test_needs_three_frames():
    lg = make()
    assert run(lg, 0.0, 1, DARK, COOL)[0] is False
    assert run(lg, 0.25, 1, DARK, COOL)[0] is False
    assert run(lg, 0.5, 1, DARK, COOL)[0] is True


def test_one_blank_frame_resets_the_count():
    lg = make()
    run(lg, 0.0, 1, DARK, COOL)
    run(lg, 0.25, 1, DARK, COOL)
    run(lg, 0.5, 0, DARK, COOL)
    assert run(lg, 0.75, 1, DARK, COOL)[0] is False


def test_decision_table():
    cases = [  # dark?, hot?, expected lights, expected fan
        (False, False, False, False),
        (True, False, True, False),
        (False, True, False, True),
        (True, True, True, True),
    ]
    for dark, hot, want_l, want_f in cases:
        lg = make()
        for i in range(3):
            lights, fan, reason = run(lg, i * 0.25, 2, DARK if dark else BRIGHT, HOT if hot else COOL)
        assert (lights, fan) == (want_l, want_f), (dark, hot, reason)


def test_vacancy_delay_10s():
    lg = make()
    for i in range(3):
        run(lg, i * 0.25, 1, DARK, HOT)           # occupied at t=0.5
    assert run(lg, 5.0, 0, DARK, HOT)[:2] == (True, True)    # 4.5 s empty: still on
    assert run(lg, 10.4, 0, DARK, HOT)[:2] == (True, True)   # 9.9 s: still on
    assert run(lg, 10.6, 0, DARK, HOT)[:2] == (False, False)  # 10.1 s: off


def test_ldr_hysteresis():
    lg = make()
    for i in range(3):
        run(lg, i * 0.25, 1, DARK, COOL)
    assert run(lg, 1, 1, MIDDLE, COOL)[0] is True     # 420: still dark
    assert run(lg, 2, 1, 460, COOL)[0] is False       # >450: bright
    assert run(lg, 3, 1, MIDDLE, COOL)[0] is False    # 420: still bright
    assert run(lg, 4, 1, 390, COOL)[0] is True        # <400: dark


def test_temperature_hysteresis():
    lg = make()
    for i in range(3):
        run(lg, i * 0.25, 1, BRIGHT, 28.0)
    assert run(lg, 1, 1, BRIGHT, 27.5)[1] is True     # between 27 and 28: stays on
    assert run(lg, 2, 1, BRIGHT, 26.9)[1] is False
    assert run(lg, 3, 1, BRIGHT, 27.5)[1] is False    # stays off until 28


def test_led_compensation_stops_flicker():
    cfg = dict(DEFAULTS, ldr_led_compensation=200)
    lg = FusionLogic(cfg)
    for i in range(3):
        run(lg, i * 0.25, 1, 300, COOL, lights_on=False)
    # lights are on now and push the LDR up to 500; minus 200 = 300 -> still dark
    assert run(lg, 1, 1, 500, COOL, lights_on=True)[0] is True


def test_ai_down_30s_turns_everything_off():
    lg = make()
    for i in range(3):
        run(lg, i * 0.25, 1, DARK, HOT)
    assert run(lg, 20, None, DARK, HOT)[:2] == (True, True)   # API failing for 19.5 s
    lights, fan, reason = run(lg, 31, None, DARK, HOT)
    assert (lights, fan) == (False, False) and "AI unavailable" in reason


def test_missing_temperature_means_fan_off():
    lg = make()
    for i in range(3):
        lights, fan, _ = run(lg, i * 0.25, 1, DARK, None)
    assert lights and not fan


def test_temperature_lost_turns_running_fan_off():
    # Fan is ON because the room is hot, then the DHT11 value is lost (None):
    # the fan must drop to its safe OFF state instead of holding the old value.
    lg = make()
    for i in range(3):
        run(lg, i * 0.25, 1, BRIGHT, HOT)
    assert run(lg, 1, 1, BRIGHT, HOT)[1] is True       # hot: fan on
    assert run(lg, 2, 1, BRIGHT, None)[1] is False     # temp lost: fan off
    lights, fan, reason = run(lg, 3, 1, BRIGHT, None)
    assert fan is False and "no temperature" in reason


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"\nall {len(tests)} tests passed")
