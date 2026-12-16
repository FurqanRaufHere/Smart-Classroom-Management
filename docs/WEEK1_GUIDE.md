# Week 1 Guide: Wiring and Arduino Firmware

This guide takes you from an empty breadboard to a working Arduino that sends sensor readings to Python and switches the lights and fan on command. Do the steps in order. Each component is wired and tested on its own before the next one is added, so if something breaks you know exactly which part caused it.

**Golden rule:** unplug the USB cable every time you change wiring. Plug it back in only to upload or test.

---

## Step 0. Install the software (once, on both laptops)

### Arduino IDE
1. Download and install **Arduino IDE 2** from arduino.cc/en/software.
2. Plug the Uno in with the USB cable.
3. In the IDE: **Tools > Board > Arduino AVR Boards > Arduino Uno**.
4. **Tools > Port**: pick the one that says "Arduino Uno" (Windows: `COM3`, `COM5`... ; Linux: `/dev/ttyACM0`; Mac: `/dev/cu.usbmodem...`).
   - No port shows up? Try another cable (some cables are charge-only). Clone boards with a CH340 chip need the CH340 driver.
5. Install the DHT library: **Sketch > Include Library > Manage Libraries**, search **"DHT sensor library"** by **Adafruit**, click Install, and when it asks, click **Install all** (this adds "Adafruit Unified Sensor" too).

### Python
1. Install **Python 3.11** from python.org. On Windows, tick **"Add python.exe to PATH"** in the installer.
2. Open a terminal in the project folder and make a virtual environment:
   ```
   python -m venv .venv
   .venv\Scripts\activate          (Windows)
   source .venv/bin/activate       (Mac/Linux)
   pip install pyserial
   ```
   We will add more packages (ultralytics, fastapi, streamlit...) in later weeks.

### Git (for the repo)
Install Git from git-scm.com. Both of you should commit your own work, since the proposal promises a clear contribution history.

---

## Step 1. Breadboard basics and power rails

- The two long rows on each side of the breadboard are the **power rails**. Mark one red row as **+5V** and one blue row as **GND**.
- Run a jumper from the Uno's **5V** pin to the red rail, and from a **GND** pin to the blue rail.
- In the middle area, each short column of 5 holes is connected together. The centre gap separates the two halves.
- On long breadboards the rails are sometimes split in the middle. If a part on the far end gets no power, add a small jumper across the split.

From now on, "5V" means the red rail and "GND" means the blue rail.

---

## Pin table (the whole project)

| Part | Arduino pin | Notes |
|---|---|---|
| LDR + 10 kΩ divider | **A0** | higher number = brighter |
| DHT11 data | **D2** | 10 kΩ pull-up only if bare 4-pin sensor |
| Fan (through 2N2222) | **D6** | via 1 kΩ to transistor base |
| 2 white LEDs (lights) | **D9** | each LED has its own 220 Ω |
| Red status LED | **D13** | via 220 Ω; ON = Python not talking |
| Serial to laptop | USB | 9600 baud |

---

## Step 2. Board test + red status LED (D13)

**Wire it:**
- Red LED **long leg (+)** → **D13**
- Red LED **short leg (−)** → **220 Ω resistor** → **GND**

**Test it:** open `arduino/test1_board/test1_board.ino`, click **Upload** (the → arrow), then open **Tools > Serial Monitor** and set it to **9600 baud**.

**Expected:** the red LED blinks once per second and the monitor prints `tick 1`, `tick 2`, ...

**If not:** LED backwards (flip it), wrong port selected, or Serial Monitor not at 9600.

---

## Step 3. LDR light sensor (A0)

The LDR's resistance drops when light hits it. Together with a fixed 10 kΩ resistor it makes a voltage divider, and A0 reads the middle point as 0 to 1023.

**Wire it:**
- **5V** → one leg of the **LDR** (the LDR has no polarity)
- Other LDR leg → **A0**
- The same point (A0 column) → **10 kΩ resistor** → **GND**

```
5V ──[LDR]──┬── A0
            │
         [10kΩ]
            │
           GND
```

**Test it:** upload `arduino/test2_ldr/test2_ldr.ino`, open Serial Monitor.

**Expected:** a high number in normal room light, a low number when you cover the LDR with your finger.

**Write down** three values: normal room light, lights off / curtains closed, and finger covering it. We start with dark < 400 and bright > 450 (from the proposal) and adjust in the lab if your numbers are very different. If the number goes **down** when it gets brighter, the LDR and the 10 kΩ are swapped.

---

## Step 4. DHT11 temperature and humidity (D2)

Check which type you have:

- **3-pin module** (small PCB): pins are marked `+`/VCC, `−`/GND and `S`/OUT/DATA. The pull-up resistor is already on the board.
  - `+` → **5V**, `−` → **GND**, `S`/OUT → **D2**
- **Bare blue sensor with 4 pins** (grille facing you, pins down, numbered left to right):
  - pin 1 → **5V**, pin 2 → **D2**, pin 3 → not connected, pin 4 → **GND**
  - plus a **10 kΩ resistor between pin 1 and pin 2** (pull-up)

**Test it:** upload `arduino/test3_dht11/test3_dht11.ino`.

**Expected:** `Temp = 24.0 C   Humidity = 55 %` every 2 seconds. Hold the sensor between your fingers for 30 seconds and the temperature should go up by a few degrees.

**If you see "Failed to read DHT11!":** data wire not on D2, VCC/GND swapped (the sensor may get warm, so unplug quickly), missing pull-up on a bare sensor, or the library isn't installed. Upload errors like `DHT.h: No such file` mean the library is missing (Step 0).

---

## Step 5. Classroom lights: 2 white LEDs (D9)

Both LEDs are driven by the same pin. Each gets **its own** 220 Ω resistor (don't share one resistor between two LEDs).

**Wire it (twice, once per LED):**
- **D9** → LED **long leg (+)**
- LED **short leg (−)** → **220 Ω** → **GND**

Easy way: run D9 to an empty breadboard column, and connect both LED long legs to that column.

**Test it:** upload `arduino/test4_leds/test4_leds.ino`.

**Expected:** both LEDs on for 2 s, off for 2 s, then a smooth fade up and down.

---

## Step 6. Fan through the 2N2222 transistor (D6)

An Arduino pin can only give about 20 mA, and a small fan needs 100 mA or more. So the pin switches a transistor, and the transistor switches the fan. The diode absorbs the voltage spike the motor makes when it turns off, which would otherwise damage the transistor or reset the board.

### Find the transistor legs first
Hold the transistor with the **flat side with writing facing you** and the legs pointing down. Read the part number printed on it:

| Printed on it | Left | Middle | Right |
|---|---|---|---|
| **PN2222A** or **2N2222A** (most kits) | Emitter | Base | Collector |
| **P2N2222A** | Collector | Base | Emitter |

If you're not sure, search for the exact printed number + "pinout" before wiring. Getting E and C swapped is the most common reason the fan doesn't spin.

### Wire it
- **D6** → **1 kΩ resistor** → transistor **Base**
- Transistor **Emitter** → **GND**
- Transistor **Collector** → fan **black (−)** wire
- Fan **red (+)** wire → **5V**
- **1N4007 diode** across the fan: the end with the **grey/white stripe** (cathode) goes to the **5V / red wire** side, the other end goes to the **collector / black wire** side.

```
          5V
           │
     ┌─────┴─────┐
     │           │
  [FAN +]     stripe
  [FAN −]    [1N4007]
     │           │
     └─────┬─────┘
           │
       Collector
D6 ─[1kΩ]─ Base     (2N2222)
       Emitter
           │
          GND
```

**Never** connect the fan directly to D6.

**Test it:** upload `arduino/test5_fan/test5_fan.ino`.

**Expected:** fan spins 3 s, stops 3 s, repeats.

**If it doesn't spin:** check the transistor orientation, check the fan wires aren't reversed, give the blades a light push (some small fans need a nudge to start). If the Arduino keeps resetting when the fan starts, the diode is missing or backwards. If the fan spins weakly, you can change the 1 kΩ base resistor to 470 Ω.

---

## Step 7. Upload the real firmware

Everything is now wired at the same time. Open `arduino/smart_classroom/smart_classroom.ino` and upload it.

### What it does
- Every second it sends one line:
  `{"ldr":612,"temp":24.0,"hum":55,"light":0,"fan":0,"hb":0}`
  (`temp`/`hum` become `null` if the DHT11 read fails; `hb` is 1 when Python is connected)
- It understands these commands (one per line):

  | Command | Meaning | Reply |
  |---|---|---|
  | `L1` / `L0` | lights on / off | `{"ack":"L1","light":1,"fan":0}` |
  | `F1` / `F0` | fan on / off | `{"ack":"F1","light":1,"fan":1}` |
  | `H` | heartbeat ("I'm still here") | no reply |

- **Safety:** any command counts as a heartbeat. If nothing arrives for **5 seconds**, it switches the lights and fan **off**, turns the **red LED on**, and prints `{"event":"heartbeat_lost"}`. That's why the red LED is on right after upload: Python isn't talking to it yet.

### Quick check with the Serial Monitor
1. Serial Monitor at **9600 baud**, line ending set to **Newline**.
2. You should see a JSON line every second. Cover the LDR and watch `ldr` drop.
3. Type `L1` and press Enter. The LEDs turn on, the red LED turns off, and you get an ACK.
4. Wait 5 seconds without typing. The LEDs turn off and the red LED comes back on. **That's the safety feature working, not a bug.** (Typing fast enough to keep it alive by hand is annoying, which is what the Python script below is for.)

---

## Step 8. Test the link from Python

**Close the Serial Monitor first.** Only one program can use the port at a time.

```
pip install pyserial
python tests/serial_test.py
```

It finds the Arduino port on its own (or use `--port COM5`) and runs four checks:

1. sensor lines arrive and are valid JSON
2. `L1`, `F1`, `L0`, `F0` are each ACKed (it prints how many ms each ACK took)
3. after it goes silent, the Arduino reports `heartbeat_lost` in about 5 s and turns everything off
4. one heartbeat brings it back (`heartbeat_ok`)

You should see `ALL TESTS PASSED`. To control things by hand, with heartbeats sent for you:

```
python tests/serial_test.py --interactive
```

Note: opening the serial port restarts the Uno, so the script waits 2 seconds before talking. The Week 3 controller will do the same.

---

## Week 1 done checklist

- [ ] All 5 test sketches worked
- [ ] LDR values written down (room light / dark / covered)
- [ ] Full firmware uploaded, JSON appears every second
- [ ] `serial_test.py` prints ALL TESTS PASSED
- [ ] Photo of the finished breadboard taken (useful for the report)
- [ ] Code committed to GitHub

## Common problems

| Symptom | Likely cause |
|---|---|
| Upload fails: "port busy" / "access denied" | Serial Monitor or the Python script still has the port open. Close it. |
| Upload fails: "not in sync" | Wrong board or port selected, or a wire is plugged into D0/D1 (keep those two pins free; they're used by USB). |
| Board resets when the fan starts | Flyback diode missing or backwards. |
| Everything turns off after 5 s | Normal: nothing is sending heartbeats. Use `serial_test.py --interactive`. |
| `temp` is always `null` | DHT11 wiring or missing pull-up resistor on a bare sensor. |
