# Week 3 Guide: The Controller (connecting the AI to the Arduino)

This is the week everything gets connected. When you finish, someone walks in front of the webcam, you cover the LDR, and the white LEDs switch on by themselves. Everything is logged to a database.

```
webcam ──> controller ──> API (YOLO) ──> "2 people"
                │
Arduino ──> LDR / temp ──> controller decides ──> L1 / F1 ──> Arduino ──> LEDs / fan
                                    │
                                    └──> logs/smart_classroom.db
```

The rule (from the proposal): **Lights = someone there AND dark. Fan = someone there AND hot.**

Do the parts **in order**. Each one checks something the next one needs.

---

## Before you start: get the new files

1. Download the new zip and right-click it, then choose **Extract All...** and pick your `E:\` drive. You get `E:\smart-classroom-week3\smart-classroom`.
2. In VS Code: **File > Open Folder...** and open `E:\smart-classroom-week3\smart-classroom`.
3. Open the terminal: **Terminal > New Terminal**. It opens in the project folder.

All commands below assume the terminal is in `E:\smart-classroom-week3\smart-classroom` unless a step says `cd` somewhere else.

You don't need to install anything new. Everything was installed in Week 2.

---

## Part A. Upload the real firmware to the Arduino

So far the Arduino has been running test sketches. Now it gets the real program.

1. Plug in the Arduino (all your wiring stays exactly as it is).
2. In **Arduino IDE**: **File > Open...** and go to
   `E:\smart-classroom-week3\smart-classroom\arduino\smart_classroom\smart_classroom.ino`
3. Check **Tools > Board** says **Arduino Uno** and **Tools > Port** says **COM13**.
4. Click **Upload** (the → arrow). Wait for "Done uploading".

**What you should see right away:** the **red LED is ON**. That's correct. It means "Python isn't talking to me yet".

### Quick check in the Serial Monitor
1. **Tools > Serial Monitor**. Set the bottom-right boxes to **Newline** and **9600 baud**.
2. Every second a line like this appears:
   `{"ldr":612,"temp":17.0,"hum":65,"light":0,"fan":0,"hb":0}`
3. Cover the LDR with your finger. `ldr` drops to about 300.
4. Type `L1` in the box at the top and press **Enter**. The white LEDs turn on, the red LED turns off, and you see `{"ack":"L1","light":1,"fan":0}`.
5. Now wait 5 seconds without typing. The LEDs go off and the red LED comes back on. **This is the safety feature**, not a fault.
6. Type `F1` and press Enter. The fan spins for 5 seconds, then stops for the same reason.

**Now close the Serial Monitor** (click the X on its tab). This matters: if it stays open, Python can't use COM13.

---

## Part B. Test the serial link from Python

In the VS Code terminal:
```
python tests\serial_test.py --port COM13
```

It takes about 20 seconds. You see the LEDs and fan switch on and off, then everything turns off by itself (that's the heartbeat test). The last line should be:
```
ALL TESTS PASSED
```

**If you get `could not open port 'COM13': PermissionError`**, the Serial Monitor (or another Python window) still has the port. Close it and try again.

---

## Part C. Test the decision logic (no hardware needed)

```
python tests\test_decision.py
```
Expected ending: `all 10 tests passed`. These tests check the rule on its own: 3 frames to count as occupied, 10 s before empty, the 400/450 and 27/28 bands, and the 30 s "AI down" rule.

---

## Part D. Tune `config.json` for your room

Open `controller\config.json` in VS Code. Here's what each setting does:

| Setting | Now | What it means |
|---|---|---|
| `serial_port` | `"COM13"` | your Arduino's port (`"auto"` also works) |
| `camera_index` | `0` | same number that worked in `webcam_test.py` |
| `show_window` | `true` | shows the live camera window with boxes and status |
| `ldr_dark_below` / `ldr_bright_above` | `400` / `450` | below 400 = dark; only counts as bright again above 450 |
| `ldr_led_compensation` | `0` | see D1 below |
| `temp_hot_at` / `temp_cool_below` | `28` / `27` | see D2 below |
| `occupied_frames` | `3` | frames in a row with a person before "occupied" |
| `vacancy_seconds` | `10` | seconds with nobody before "empty" |
| `ai_timeout_seconds` | `30` | no AI answer this long, so switch everything off |

Save the file (**Ctrl+S**) after any change. The controller reads it when it starts.

### D1. Stop the LEDs fooling the LDR
You noticed the white LEDs shine on the LDR. When the lights come on, the LDR thinks the room got bright, so the lights turn off, then on again, and so on. Fix it in two ways:

1. **Physically:** bend the LEDs away from the LDR, or put a small paper tube or a bit of black tape around the LDR's sides so it only sees light from above.
2. **In software:** measure how much the LEDs add, and tell the controller to subtract it.
   ```
   python tests\serial_test.py --port COM13 --interactive
   ```
   - Cover the LDR the way you'll do it in the demo (hand held above it, not touching). Read the `ldr` value. Say it's **300**.
   - Type `L1` and press Enter. Keep covering it the same way and read `ldr` again. Say it's **380**.
   - The difference is **80**. Type `q` and press Enter to quit.
   - In `config.json` set `"ldr_led_compensation": 100` (the difference plus a little extra).

   If the difference is 0 or very small after you shield the LDR, leave it at 0.

### D2. Testing the fan at home
Your room is about 17 °C, so it will never reach 28 °C and the fan will never come on. For testing at home only, change:
```
"temp_hot_at": 20.0,
"temp_cool_below": 19.0,
```
Then hold the DHT11 between your fingers (or breathe warm air on it) to push it over 20 °C. **Put them back to 28 and 27 before the lab demo**, or set them to about 2 degrees above the lab temperature on the day.

---

## Part E. Run the whole system

You need **two terminals**: one for the API, one for the controller.

**Terminal 1: the AI service**
```
cd api
python main.py
```
Wait for `Uvicorn running on http://127.0.0.1:8000`. Leave it running.

**Terminal 2: the controller.** In VS Code click the **+** at the top right of the terminal panel to open a second terminal, then:
```
cd controller
python main.py
```

**Make sure nothing else is using the camera** (close `yolo_webcam.py` and `webcam_test.py`) or **COM13** (close the Serial Monitor).

### What you should see
In the terminal:
```
18:40:01 [db] logging to E:\smart-classroom-week3\smart-classroom\logs\smart_classroom.db
18:40:02 [api] connected to http://127.0.0.1:8000
18:40:04 [arduino] connected on COM13
18:40:05 [status] people=1 ldr=612 temp=17.0 | lights OFF: 1 person, LDR 612 > 450; fan OFF: 17.0 C < 27.0
```
- A camera window with green boxes and a black status bar on top (people, LDR, temp, lights, fan, Arduino online, AI ok).
- The red LED on the Arduino goes **off** (Python is sending heartbeats).

### Try it
1. Sit in front of the camera and **cover the LDR**. Within about 1 second:
   ```
   [cmd] L1 lights ON ACK in 12 ms | lights ON: 1 person, LDR 300 < 400; ...
   ```
   and the white LEDs turn on.
2. Uncover the LDR. The lights turn off once LDR goes above 450.
3. Cover it again and then **walk out of the camera's view**. The lights stay on for about 10 seconds, then turn off. The status bar counts it down ("nobody seen for 7 s").
4. With you in view, warm the DHT11 past `temp_hot_at`. The fan starts. When it cools below `temp_cool_below`, it stops.

**To stop:** click the camera window and press **q**, or press **Ctrl+C** in terminal 2. The controller switches the lights and fan off before it exits.

---

## Part F. Look at what was logged

Every second the controller writes a row to `logs\smart_classroom.db` (table `readings`), and every command goes into the `events` table with whether the ACK arrived and how long it took. In a terminal in the project folder:
```
python tests\show_db.py
```
You get the last 10 readings and last 10 events. The `ack_ms` numbers in the events are your NFR2 measurement (target: change within 2 s). Next week the dashboard draws charts from this same database.

---

## Part G. Try the failure cases (from the proposal's test plan)

| Do this | Expected |
|---|---|
| Person in view, LDR covered | lights on within 2 s |
| Leave the camera view | lights and fan off after about 10 s |
| Nobody in view, LDR covered | lights stay off |
| Warm the DHT11 with a person in view | fan on at `temp_hot_at`, off below `temp_cool_below` |
| **Unplug the Arduino USB** while running | terminal: `[arduino] disconnected ... retrying every 2 s`, window says `Arduino: OFFLINE` |
| **Plug it back in** | within about 5 s: `[arduino] connected on COM13`, lights/fan come back to the right state |
| **Stop the API** (Ctrl+C in terminal 1) | `[api] no answer ...`; after 30 s the window says `AI: UNAVAILABLE` and everything turns off |
| Start the API again (`python main.py`) | `[api] connected`, back to normal |
| **Stop the controller** with Ctrl+C | lights and fan go off, red LED comes on within 5 s |

Take screenshots of the terminal and window for each one. They go straight into your report.

---

## Common problems

| Message | Fix |
|---|---|
| `[arduino]` never says connected | Serial Monitor still open, wrong `serial_port` in config.json, or the USB cable is loose. |
| `[api] no answer from http://127.0.0.1:8000` | Terminal 1 isn't running `python main.py`, or it crashed (look at it). |
| `[camera] camera 0 not found` | Another program has the camera, or try `"camera_index": 1`. |
| Lights flicker on/off | LEDs are lighting up the LDR. Do Part D1. |
| Fan never turns on | Room is cooler than `temp_hot_at`. See Part D2. |
| `ModuleNotFoundError` | Run the command from the folder the guide says (`api` or `controller`). |

## Week 3 done checklist
- [ ] Firmware uploaded; Serial Monitor shows JSON and `L1` works
- [ ] `serial_test.py` prints ALL TESTS PASSED
- [ ] `test_decision.py` prints all 10 tests passed
- [ ] LDR shielded and/or `ldr_led_compensation` set
- [ ] Full system: person + covered LDR turns the LEDs on
- [ ] Unplug test and API-stop test done
- [ ] `show_db.py` shows readings and events
- [ ] Code committed to GitHub
