"""
Fusion logic: decides what the lights and fan should do.

    Lights = Occupied AND Dark
    Fan    = Occupied AND Hot

Occupied: a person is detected in `occupied_frames` consecutive frames.
          Becomes empty only after `vacancy_seconds` with no person.
Dark:     LDR < ldr_dark_below; back to bright only when LDR > ldr_bright_above.
Hot:      temp >= temp_hot_at; back to cool only when temp < temp_cool_below.
AI down:  no successful detection for `ai_timeout_seconds` -> treated as empty,
          so both devices switch off.

This file has no hardware or network code, so it can be tested on its own
(see tests/test_decision.py).
"""


class FusionLogic:
    def __init__(self, cfg):
        self.cfg = cfg
        self.occupied = False
        self.dark = False
        self.hot = False
        self.person_streak = 0          # consecutive frames with a person
        self.last_person_time = None
        self.last_detection_time = None  # last successful API answer
        self.start_time = None

    # ---------- the three conditions ----------
    def update_occupancy(self, now, person_count):
        """person_count is None when the camera/API failed this cycle."""
        if self.start_time is None:
            self.start_time = now

        if person_count is not None:
            self.last_detection_time = now
            if person_count > 0:
                self.person_streak += 1
                if self.person_streak >= self.cfg["occupied_frames"]:
                    self.occupied = True
                    self.last_person_time = now
            else:
                self.person_streak = 0
                if self.occupied and now - self.last_person_time >= self.cfg["vacancy_seconds"]:
                    self.occupied = False

        if not self.ai_available(now):
            self.occupied = False
            self.person_streak = 0

    def ai_available(self, now):
        ref = self.last_detection_time if self.last_detection_time is not None else self.start_time
        return ref is not None and now - ref < self.cfg["ai_timeout_seconds"]

    def effective_ldr(self, ldr, lights_on):
        # The room LEDs shine on the LDR. While they are on, subtract their
        # contribution so the lights don't switch themselves off.
        if ldr is None:
            return None
        return ldr - (self.cfg["ldr_led_compensation"] if lights_on else 0)

    def update_dark(self, ldr):
        if ldr is None:
            return
        if ldr < self.cfg["ldr_dark_below"]:
            self.dark = True
        elif ldr > self.cfg["ldr_bright_above"]:
            self.dark = False
        # in between: keep the previous state (hysteresis)

    def update_hot(self, temp):
        # No valid temperature (DHT11 returned null for too long) -> safe
        # state: force the fan OFF instead of acting on a stale reading.
        if temp is None:
            self.hot = False
            return
        if temp >= self.cfg["temp_hot_at"]:
            self.hot = True
        elif temp < self.cfg["temp_cool_below"]:
            self.hot = False

    # ---------- one decision ----------
    def decide(self, now, person_count, ldr, temp, lights_on=False):
        """Returns (lights, fan, reason)."""
        self.update_occupancy(now, person_count)
        eff_ldr = self.effective_ldr(ldr, lights_on)
        self.update_dark(eff_ldr)
        self.update_hot(temp)

        lights = self.occupied and self.dark
        fan = self.occupied and self.hot

        if not self.ai_available(now):
            return False, False, f"AI unavailable for {self.cfg['ai_timeout_seconds']} s: devices off"
        if not self.occupied:
            if self.person_streak > 0:
                return False, False, (f"checking: person in {self.person_streak}/"
                                      f"{self.cfg['occupied_frames']} frames")
            return False, False, "room empty: devices off"

        c = self.cfg
        if person_count == 0:
            gone = now - self.last_person_time
            people = f"nobody seen for {gone:.0f} s (empty at {c['vacancy_seconds']} s)"
        elif person_count is None:
            people = "no AI answer this frame"
        else:
            people = f"{person_count} {'person' if person_count == 1 else 'people'}"

        if eff_ldr is None:
            light_txt = "lights OFF: no LDR reading"
        elif lights:
            why = (f"< {c['ldr_dark_below']}" if eff_ldr < c["ldr_dark_below"]
                   else f"still dark until > {c['ldr_bright_above']}")
            light_txt = f"lights ON: {people}, LDR {eff_ldr} {why}"
        else:
            why = (f"> {c['ldr_bright_above']}" if eff_ldr > c["ldr_bright_above"]
                   else f"still bright until < {c['ldr_dark_below']}")
            light_txt = f"lights OFF: {people}, LDR {eff_ldr} {why}"

        if temp is None:
            fan_txt = "fan OFF: no temperature reading"
        elif fan:
            why = (f">= {c['temp_hot_at']}" if temp >= c["temp_hot_at"]
                   else f"still hot until < {c['temp_cool_below']}")
            fan_txt = f"fan ON: {temp:.1f} C {why}"
        else:
            why = (f"< {c['temp_cool_below']}" if temp < c["temp_cool_below"]
                   else f"still cool until >= {c['temp_hot_at']}")
            fan_txt = f"fan OFF: {temp:.1f} C {why}"
        return lights, fan, f"{light_txt}; {fan_txt}"
