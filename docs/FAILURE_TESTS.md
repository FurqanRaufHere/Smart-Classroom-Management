# Failure & Reliability Tests

This is the test plan for Requirement 3 (reliability). It checks that the
controller survives common failures **without crashing**, recovers by itself,
and records each failure/recovery in the database so it shows on the dashboard.

**How to watch what happens**
- The controller terminal prints `[event] ...` lines for each transition.
- The dashboard **History → Recent events** table shows the same transitions
  (device `arduino` / `ai` / `sensor`, action `online` / `offline` /
  `temp-ok` / `temp-lost`).
- Or run `python tests\show_db.py` to print the latest readings and events.

**Before you start:** API running (`cd api` then `python main.py`), controller
running (`cd controller` then `python main.py`), dashboard open
(`streamlit run dashboard\app.py`). Arduino on the port in `config.json`
(currently `COM15`).

Fill in the **Actual** and **Pass/Fail** columns while testing on the hardware.

---

## Automated logic tests (run these first, no hardware needed)

| # | Test | Steps | Expected | Actual | Pass/Fail |
|---|------|-------|----------|--------|-----------|
| A1 | Decision rules | `python tests\test_decision.py` | Prints `all 11 tests passed` | | |
| A2 | Reliability logic | `python tests\test_reliability.py` | Prints `all 5 tests passed` | | |

---

## Hardware failure tests

| # | Test | Steps | Expected | Actual | Pass/Fail |
|---|------|-------|----------|--------|-----------|
| 1 | **Arduino unplugged mid-run** | While everything is running, pull out the Arduino USB cable. | Controller keeps running (no crash). Terminal shows `[arduino] disconnected ... retrying every 2 s` and `[event] arduino OFFLINE`. Dashboard Live page shows **Arduino OFFLINE** (red); an `arduino / offline` row appears in events. Sensor values stop updating. | | |
| 2 | **Arduino reconnects by itself** | Plug the USB cable back in (same port). Wait ~5 s. | Terminal shows `[arduino] connected on COM15` and `[event] arduino online`. Dashboard shows **Arduino ONLINE** (green); an `arduino / online` event is logged. Readings resume. | | |
| 3 | **Light/fan state resent after reconnect** | Before unplugging, make the room occupied + dark so the **lights are ON**. Unplug, wait 5 s, plug back in. | After reconnecting, the lights (and fan if it was on) return to the correct state within ~2 s — the controller resends the current command because the reset Arduino came back with everything off. | | |
| 4 | **API stopped → AI offline → safe state** | With lights/fan ON, press `Ctrl+C` in the **API** terminal. Keep watching. | Controller keeps running and keeps logging readings every second. Within a moment the terminal shows the API is not answering. After `ai_timeout_seconds` (30 s) the AI is marked offline: `[event] AI OFFLINE`, an `ai / offline` event is logged, and **lights and fan both switch OFF** (safe state). Dashboard shows **AI service OFFLINE** (red). | | |
| 5 | **API recovers** | Restart the API (`cd api` then `python main.py`). | Within a few seconds the detector answers again: `[event] AI online`, an `ai / online` event is logged, dashboard shows **AI service ONLINE**, and normal behaviour resumes (lights/fan follow the room again). | | |
| 6 | **DHT11 null for a short time (<30 s)** | Briefly interfere with the DHT11 so it returns null for a few seconds (e.g. a very short disconnect of the data pin, if safe to do). | No crash. The last good temperature is kept, so the fan holds its current state. After 3 bad readings in a row a `sensor` warning event may appear. | | |
| 7 | **DHT11 null for > 30 s → fan OFF** | Keep the DHT11 returning null (or disconnected) for more than `temp_timeout_seconds` (30 s). | No crash. `[event] temperature LOST` prints, a `sensor / temp-lost` event is logged, and the **fan is forced OFF** (safe state) even if the room was hot. When a valid temperature returns, `sensor / temp-ok` is logged and the fan rule resumes. | | |
| 8 | **Python killed (controller closed)** | Stop the controller the hard way: close its terminal window (not a clean `Ctrl+C`). | Because the controller stops sending the heartbeat, the Arduino's built-in 5 s failsafe turns the **lights and fan OFF and the red LED ON** within 5 s — no command from Python needed. (A clean `Ctrl+C` also switches them off immediately before exit.) | | |
| 9 | **Camera unplugged / busy** | Unplug the webcam, or open it in another app, while running. | No crash. Person count stops updating; after `ai_timeout_seconds` with no detections the room is treated as empty and devices go to the safe state. Reconnecting the camera resumes detection. | | |

---

## Notes

- **What counts as "offline":** the Arduino is offline if the USB link drops
  **or** no sensor line arrives for 3 s. Either way an `arduino / offline`
  event is logged. The AI is offline if the detector has not answered for
  `ai_timeout_seconds`.
- **Config knobs** (in `controller/config.json`): `ai_timeout_seconds`,
  `temp_timeout_seconds`, `vacancy_seconds`. Lower them temporarily to make a
  test faster to observe, then put them back for the demo.
- Take a screenshot of the terminal and the dashboard events table for each
  row — they go straight into the report.
