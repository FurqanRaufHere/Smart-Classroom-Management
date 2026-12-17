"""
Smart Classroom controller.

Ties everything together, about 4 times per second:
  webcam frame -> detection API -> person count
  Arduino      -> LDR, temperature, humidity
  fusion rule  -> lights = occupied AND dark, fan = occupied AND hot
  -> sends L1/L0/F1/F0 to the Arduino (waits for ACK)
  -> logs to SQLite (readings every second, events on every command)

Run (with the API already running in another terminal):
    cd controller
    python main.py

Settings are in config.json next to this file.
Stop with q in the preview window, or Ctrl+C in the terminal.
"""
import time

import cv2

from arduino_link import ArduinoLink
from config import load_config
from database import Database
from decision import FusionLogic
from vision import Camera, DetectorClient

COMMAND_RETRY_SECONDS = 1.0


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def log_transitions(db, prev, arduino_online, ai_online, temp_valid, cfg):
    """Write an events row whenever Arduino / AI / temperature goes offline or
    comes back, so the dashboard shows each failure and recovery."""
    if prev["arduino"] is not None and prev["arduino"] != arduino_online:
        db.log_event("arduino", "online" if arduino_online else "offline",
                     "reconnected" if arduino_online
                     else "unplugged / no sensor data")
        log(f"[event] arduino {'online' if arduino_online else 'OFFLINE'}")
    if prev["ai"] is not None and prev["ai"] != ai_online:
        db.log_event("ai", "online" if ai_online else "offline",
                     "detector responded" if ai_online
                     else f"no response for {cfg['ai_timeout_seconds']} s: safe state")
        log(f"[event] AI {'online' if ai_online else 'OFFLINE'}")
    if prev["temp"] is not None and prev["temp"] != temp_valid:
        db.log_event("sensor", "temp-ok" if temp_valid else "temp-lost",
                     "DHT11 temperature available" if temp_valid
                     else f"no valid temperature for {cfg['temp_timeout_seconds']} s: fan OFF")
        log(f"[event] temperature {'ok' if temp_valid else 'LOST'}")
    prev["arduino"], prev["ai"], prev["temp"] = arduino_online, ai_online, temp_valid


def draw_preview(frame, result, sensors, lights, fan, reason, flags):
    if result:
        for det in result["detections"]:
            x1, y1, x2, y2 = det["bbox"]
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 200, 0), 2)
            cv2.putText(frame, f"person {det['confidence']:.2f}", (x1, max(y1 - 8, 15)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 200, 0), 2)
    ldr, temp, hum = sensors
    lines = [
        f"People: {result['person_count'] if result else '-'}   "
        f"Occupied: {'YES' if flags['occupied'] else 'no'}",
        f"LDR: {ldr if ldr is not None else '-'}   "
        f"Temp: {f'{temp:.1f} C' if temp is not None else '-'}   "
        f"Hum: {f'{hum:.0f} %' if hum is not None else '-'}",
        f"Lights: {'ON' if lights else 'off'}   Fan: {'ON' if fan else 'off'}   "
        f"Arduino: {'online' if flags['arduino'] else 'OFFLINE'}   "
        f"AI: {'ok' if flags['ai'] else 'UNAVAILABLE'}",
    ]
    h = 25 * len(lines) + 35
    cv2.rectangle(frame, (0, 0), (frame.shape[1], h), (0, 0, 0), -1)
    for i, text in enumerate(lines):
        cv2.putText(frame, text, (10, 25 + 25 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
    cv2.putText(frame, reason[:90], (10, 25 + 25 * len(lines)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
    cv2.imshow("Smart Classroom controller (press q to quit)", frame)


def main():
    cfg = load_config()
    log(f"[config] port={cfg['serial_port']} api={cfg['api_url']} camera={cfg['camera_index']}")
    log(f"[config] dark<{cfg['ldr_dark_below']} bright>{cfg['ldr_bright_above']} "
        f"hot>={cfg['temp_hot_at']} cool<{cfg['temp_cool_below']} "
        f"led_comp={cfg['ldr_led_compensation']}")
    db = Database(cfg["database"])
    log(f"[db] logging to {db.path}")

    arduino = ArduinoLink(cfg["serial_port"], cfg["baud_rate"], log=log).start()
    camera = Camera(cfg["camera_index"], log=log)
    api = DetectorClient(cfg["api_url"], cfg["api_request_timeout"], log=log)
    logic = FusionLogic(cfg)

    last_log = 0.0
    last_sent = {}           # cmd -> time, so a missing ACK doesn't flood the Arduino
    last_state = None
    last_status = 0.0
    prev_flags = {"arduino": None, "ai": None, "temp": None}   # for transition logging

    try:
        while True:
            t_cycle = time.time()

            # 1. AI: how many people?
            frame = camera.read()
            result = api.detect(frame) if frame is not None else None
            person_count = result["person_count"] if result else None

            # 2. sensors (latest valid values from the Arduino)
            ldr, hum = arduino.ldr, arduino.hum
            online = arduino.online

            # 3. decide
            now = time.time()
            # DHT11 safe state: after temp_timeout_seconds with no VALID
            # temperature, treat it as unknown so the fan holds OFF instead of
            # acting on a stale value.
            temp = arduino.fresh_temp(cfg["temp_timeout_seconds"], now)
            want_light, want_fan, reason = logic.decide(now, person_count, ldr, temp,
                                                        lights_on=arduino.light_on)
            ai_now = logic.ai_available(now)
            if not online:
                reason = "Arduino offline: " + reason

            # 3b. record offline/online transitions so they show on the dashboard
            log_transitions(db, prev_flags, online, ai_now, temp is not None, cfg)

            # 4. act: only send a command when the Arduino's state is different
            if online:
                for device, want, have, on_cmd, off_cmd in (
                        ("lights", want_light, arduino.light_on, "L1", "L0"),
                        ("fan", want_fan, arduino.fan_on, "F1", "F0")):
                    if want == have:
                        continue
                    cmd = on_cmd if want else off_cmd
                    if now - last_sent.get(cmd, 0) < COMMAND_RETRY_SECONDS:
                        continue
                    last_sent[cmd] = now
                    ok, ms = arduino.command(cmd)
                    action = "ON" if want else "OFF"
                    db.log_event(device, action, reason, ok, ms)
                    log(f"[cmd] {cmd} {device} {action} "
                        f"{'ACK in ' + str(ms) + ' ms' if ok else 'NO ACK'} | {reason}")

            # 5. log link / sensor events
            while not arduino.events.empty():
                kind, text = arduino.events.get_nowait()
                db.log_event(kind, "info", text)

            # 6. readings row once per second
            if now - last_log >= cfg["log_every_seconds"]:
                last_log = now
                db.log_reading({
                    "person_count": person_count,
                    "max_confidence": max((d["confidence"] for d in result["detections"]),
                                          default=None) if result else None,
                    "ldr": ldr, "temperature": temp, "humidity": hum,
                    "light_state": arduino.light_on, "fan_state": arduino.fan_on,
                    "occupied": logic.occupied, "arduino_online": online,
                    "ai_online": logic.ai_available(now),
                    "inference_ms": result["inference_ms"] if result else None,
                    "reason": reason,
                })
            # print when something important changes, plus a status line every 5 s
            state = (want_light, want_fan, logic.occupied, online, logic.ai_available(now))
            if state != last_state or now - last_status >= 5:
                log(f"[status] people={person_count if person_count is not None else '-'} "
                    f"ldr={ldr} temp={temp} | {reason}")
                last_state, last_status = state, now

            # 7. preview window
            if cfg["show_window"] and frame is not None:
                draw_preview(frame, result, (ldr, temp, hum), arduino.light_on, arduino.fan_on,
                             reason, {"occupied": logic.occupied, "arduino": online,
                                      "ai": logic.ai_available(now)})
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

            time.sleep(max(0.0, cfg["cycle_seconds"] - (time.time() - t_cycle)))
    except KeyboardInterrupt:
        pass
    finally:
        log("[controller] stopping: switching lights and fan off")
        if arduino.online:
            for cmd, device in (("L0", "lights"), ("F0", "fan")):
                ok, ms = arduino.command(cmd)
                db.log_event(device, "OFF", "controller stopped", ok, ms)
        arduino.stop()
        camera.release()
        cv2.destroyAllWindows()
        db.close()


if __name__ == "__main__":
    main()
