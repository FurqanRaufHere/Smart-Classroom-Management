"""
Week 1 serial link test for the Smart Classroom firmware.

Usage
-----
    pip install pyserial
    python tests/serial_test.py               # auto-detect port, run automatic test
    python tests/serial_test.py --port COM5   # pick the port yourself
    python tests/serial_test.py --interactive # type L1 / L0 / F1 / F0 yourself

The automatic test:
  1. waits for sensor JSON lines and checks they parse,
  2. sends L1, F1, L0, F0 and checks each one is ACKed,
  3. stops sending heartbeats and checks the Arduino reports heartbeat_lost
     (devices off, red LED on) after about 5 seconds.

Close the Arduino IDE Serial Monitor first: only one program can use the port.
"""
import argparse
import json
import sys
import threading
import time

import serial
from serial.tools import list_ports

BAUD = 9600


def find_port():
    for p in list_ports.comports():
        text = f"{p.description} {p.manufacturer or ''}".lower()
        if "arduino" in text or "ch340" in text or "usb serial" in text or "usb-serial" in text:
            return p.device
    ports = [p.device for p in list_ports.comports()]
    return ports[0] if ports else None


def read_json(ser, timeout):
    """Return the next valid JSON line, or None after `timeout` seconds."""
    end = time.time() + timeout
    while time.time() < end:
        raw = ser.readline().decode(errors="ignore").strip()
        if not raw:
            continue
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            print(f"  (non-JSON line ignored: {raw!r})")
    return None


def send(ser, cmd):
    ser.write((cmd + "\n").encode())


def wait_for(ser, predicate, timeout, show=True):
    end = time.time() + timeout
    while time.time() < end:
        msg = read_json(ser, end - time.time())
        if msg is None:
            break
        if show:
            print("  <-", msg)
        if predicate(msg):
            return msg
    return None


def auto_test(ser):
    ok = True

    print("\n[1] Waiting for sensor readings...")
    for _ in range(3):
        msg = wait_for(ser, lambda m: "ldr" in m, 3)
        if not msg:
            print("  FAIL: no sensor line received")
            return False
        if msg.get("temp") is None:
            print("  WARNING: temp is null -> DHT11 read failed (check wiring on D2)")

    print("\n[2] Sending commands and checking ACKs...")
    for cmd in ["L1", "F1", "L0", "F0"]:
        t0 = time.time()
        send(ser, cmd)
        print(f"  -> {cmd}")
        ack = wait_for(ser, lambda m: m.get("ack") == cmd, 2)
        if ack:
            print(f"  PASS {cmd} acked in {(time.time() - t0) * 1000:.0f} ms")
        else:
            print(f"  FAIL {cmd} not acked")
            ok = False
        time.sleep(1.5)  # time to see the LEDs / fan change

    print("\n[3] Turning lights + fan on, then going silent (no heartbeat)...")
    send(ser, "L1")
    send(ser, "F1")
    t0 = time.time()
    lost = wait_for(ser, lambda m: m.get("event") == "heartbeat_lost", 8)
    if lost:
        print(f"  PASS heartbeat_lost after {time.time() - t0:.1f} s "
              "(lights + fan should be OFF, red LED ON)")
    else:
        print("  FAIL no heartbeat_lost event")
        ok = False

    print("\n[4] Sending a heartbeat to recover...")
    send(ser, "H")
    if wait_for(ser, lambda m: m.get("event") == "heartbeat_ok", 3):
        print("  PASS heartbeat_ok (red LED should be OFF)")
    else:
        print("  FAIL no heartbeat_ok event")
        ok = False

    print("\nALL TESTS PASSED" if ok else "\nSOME TESTS FAILED")
    return ok


def interactive(ser):
    stop = threading.Event()

    def heartbeat():
        while not stop.is_set():
            send(ser, "H")
            time.sleep(1)

    def reader():
        while not stop.is_set():
            raw = ser.readline().decode(errors="ignore").strip()
            if raw:
                print("  <-", raw)

    threading.Thread(target=heartbeat, daemon=True).start()
    threading.Thread(target=reader, daemon=True).start()
    print("Type L1, L0, F1, F0 and press Enter. Type q to quit.")
    print("(A heartbeat is sent every second, so devices stay on.)")
    try:
        while True:
            cmd = input().strip().upper()
            if cmd == "Q":
                break
            if cmd:
                send(ser, cmd)
    except (KeyboardInterrupt, EOFError):
        pass
    stop.set()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="e.g. COM5 or /dev/ttyACM0")
    ap.add_argument("--interactive", action="store_true")
    args = ap.parse_args()

    port = args.port or find_port()
    if not port:
        sys.exit("No serial port found. Is the Arduino plugged in?")
    print(f"Opening {port} at {BAUD} baud...")
    ser = serial.Serial(port, BAUD, timeout=1)
    time.sleep(2)  # opening the port resets the Uno; give it time to boot
    ser.reset_input_buffer()

    try:
        if args.interactive:
            interactive(ser)
            return
        sys.exit(0 if auto_test(ser) else 1)
    finally:
        ser.close()


if __name__ == "__main__":
    main()
