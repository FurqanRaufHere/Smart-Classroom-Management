"""
Serial link to the Arduino running arduino/smart_classroom/smart_classroom.ino.

A background thread:
  * opens the port (retries every 2 s if the Arduino is unplugged),
  * reads the JSON lines and keeps the latest valid sensor values,
  * sends a heartbeat "H" every second so the Arduino's 5 s failsafe stays quiet.

The main program calls `command("L1")` etc., which waits for the ACK.
"""
import json
import queue
import threading
import time

import serial
from serial.tools import list_ports

RECONNECT_SECONDS = 2.0
HEARTBEAT_SECONDS = 1.0
STALE_SECONDS = 3.0          # no sensor line for this long -> sensors offline
INVALID_WARN_COUNT = 3       # proposal: warn after 3 invalid readings in a row


def find_arduino_port():
    for p in list_ports.comports():
        text = f"{p.description} {p.manufacturer or ''}".lower()
        if any(k in text for k in ("arduino", "ch340", "usb serial", "usb-serial")):
            return p.device
    return None


class ArduinoLink:
    def __init__(self, port="auto", baud=9600, log=print):
        self.port = port
        self.baud = baud
        self.log = log
        self.ser = None
        self.write_lock = threading.Lock()
        self.acks = queue.Queue()
        self.stop_flag = threading.Event()

        # latest known values (None until the first valid reading)
        self.ldr = None
        self.temp = None
        self.hum = None
        self.light_on = False
        self.fan_on = False
        self.last_reading_time = 0.0
        self.invalid_streak = {"ldr": 0, "temp": 0, "hum": 0}
        # time.time() of the last VALID value for each sensor (0 = never)
        self.last_valid = {"ldr": 0.0, "temp": 0.0, "hum": 0.0}
        self.events = queue.Queue()     # (kind, text) for the controller to log

    # ---------- public ----------
    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        return self

    def stop(self):
        self.stop_flag.set()

    @property
    def connected(self):
        return self.ser is not None

    @property
    def online(self):
        return self.connected and time.time() - self.last_reading_time < STALE_SECONDS

    def command(self, cmd, timeout=1.0):
        """Send L1/L0/F1/F0 and wait for its ACK. Returns (ok, milliseconds)."""
        while not self.acks.empty():          # drop old ACKs
            self.acks.get_nowait()
        t0 = time.perf_counter()
        if not self._write(cmd):
            return False, None
        end = time.time() + timeout
        while time.time() < end:
            try:
                ack = self.acks.get(timeout=max(0.0, end - time.time()))
            except queue.Empty:
                break
            if ack == cmd:
                return True, round((time.perf_counter() - t0) * 1000)
        return False, None

    # ---------- background thread ----------
    def _run(self):
        last_hb = 0.0
        while not self.stop_flag.is_set():
            if self.ser is None:
                if not self._open():
                    time.sleep(RECONNECT_SECONDS)
                    continue
            try:
                raw = self.ser.readline()
                if raw:
                    self._handle(raw.decode(errors="ignore").strip())
                if time.time() - last_hb >= HEARTBEAT_SECONDS:
                    self._write("H")
                    last_hb = time.time()
            except (serial.SerialException, OSError) as e:
                self._lost(f"serial error: {e}")
        self._close()

    def _open(self):
        port = self.port if self.port.lower() != "auto" else find_arduino_port()
        if not port:
            return False
        try:
            ser = serial.Serial(port, self.baud, timeout=0.2)
        except (serial.SerialException, OSError):
            return False
        time.sleep(2.0)                       # opening the port resets the Uno
        ser.reset_input_buffer()
        self.ser = ser
        self.last_reading_time = 0.0
        self.light_on = self.fan_on = False   # a reset Arduino starts with both off
        self.events.put(("serial", f"connected to {port}"))
        self.log(f"[arduino] connected on {port}")
        return True

    def _close(self):
        if self.ser is not None:
            try:
                self.ser.close()
            except Exception:
                pass
        self.ser = None

    def _lost(self, why):
        if self.ser is not None:
            self.log(f"[arduino] disconnected ({why}); retrying every {RECONNECT_SECONDS:.0f} s")
            self.events.put(("serial", f"disconnected: {why}"))
        self._close()

    def _write(self, text):
        if self.ser is None:
            return False
        try:
            with self.write_lock:
                self.ser.write((text + "\n").encode())
            return True
        except (serial.SerialException, OSError) as e:
            self._lost(f"write failed: {e}")
            return False

    def _handle(self, line):
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            return                              # half lines after a reset etc.
        if "light" in msg:
            self.light_on = bool(msg["light"])
        if "fan" in msg:
            self.fan_on = bool(msg["fan"])
        if "ack" in msg:
            self.acks.put(msg["ack"])
        elif "ldr" in msg:
            self.last_reading_time = time.time()
            self._accept("ldr", msg.get("ldr"), 0, 1023)
            self._accept("temp", msg.get("temp"), -10, 60)
            self._accept("hum", msg.get("hum"), 0, 100)
        elif "event" in msg:
            self.events.put(("arduino", msg["event"]))

    def fresh_temp(self, timeout, now=None):
        """
        Temperature if a VALID one arrived within `timeout` seconds, else None.

        The DHT11 sometimes returns null. We keep the last good value for a
        short time, but after `timeout` seconds with nothing valid we report
        None so the controller can hold the fan in its safe (OFF) state.
        """
        if self.temp is None:
            return None
        now = time.time() if now is None else now
        if now - self.last_valid["temp"] > timeout:
            return None
        return self.temp

    def _accept(self, name, value, lo, hi):
        """Keep the value if valid, otherwise keep the last valid one."""
        if isinstance(value, (int, float)) and lo <= value <= hi:
            setattr(self, name, value)
            self.invalid_streak[name] = 0
            self.last_valid[name] = time.time()
            return
        self.invalid_streak[name] += 1
        if self.invalid_streak[name] == INVALID_WARN_COUNT:
            text = f"{name}: {INVALID_WARN_COUNT} invalid readings in a row (last value kept)"
            self.log(f"[arduino] WARNING {text}")
            self.events.put(("sensor", text))
