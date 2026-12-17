"""Loads config.json from the folder next to this script (or next to the .exe)."""
import json
import os
import sys

DEFAULTS = {
    "serial_port": "auto",
    "baud_rate": 9600,
    "api_url": "http://127.0.0.1:8000",
    "camera_index": 0,
    "show_window": True,
    "occupied_frames": 3,
    "vacancy_seconds": 10,
    "ldr_dark_below": 400,
    "ldr_bright_above": 450,
    "ldr_led_compensation": 0,
    "temp_hot_at": 28.0,
    "temp_cool_below": 27.0,
    "ai_timeout_seconds": 30,
    "temp_timeout_seconds": 30,
    "api_request_timeout": 2.0,
    "cycle_seconds": 0.25,
    "log_every_seconds": 1.0,
    "database": "../logs/smart_classroom.db",
    # Assumed power draw of the devices, used by the dashboard's energy-saved
    # estimate (classroom light bank + ceiling fan). Edit for your hardware.
    "led_watts": 40.0,
    "fan_watts": 75.0,
}


def is_frozen():
    """True when running as the PyInstaller-built .exe."""
    return getattr(sys, "frozen", False)


def base_dir():
    # When packaged with PyInstaller use the folder that holds the .exe,
    # otherwise the folder that holds this source file.
    if is_frozen():
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def load_config(path=None):
    path = path or os.path.join(base_dir(), "config.json")
    cfg = dict(DEFAULTS)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            cfg.update(json.load(f))
    else:
        print(f"[config] {path} not found, using defaults")
    # Resolve the database path.
    #  * Absolute path in config.json -> used as-is.
    #  * Running as the .exe        -> always <folder of the .exe>\logs\<name>,
    #                                  so the log folder sits next to the .exe.
    #  * Running from source        -> relative to this controller/ folder
    #                                  (e.g. ../logs/smart_classroom.db), exactly
    #                                  as before.
    db = cfg["database"]
    if os.path.isabs(db):
        pass
    elif is_frozen():
        db = os.path.join(base_dir(), "logs", os.path.basename(db))
    else:
        db = os.path.normpath(os.path.join(base_dir(), db))
    cfg["database"] = db
    return cfg
