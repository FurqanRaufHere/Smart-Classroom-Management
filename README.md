# Smart Classroom Management

AI-316 AIPDD semester project, Air University (BS AI).
Syed Faraz Kashif (231163) and Muhammad Furqan Rauf (231185).

An occupancy-aware lighting and fan controller. A YOLOv8n model counts people from a webcam, an Arduino Uno reads light (LDR) and temperature (DHT11), and a Python controller turns the lights on only when the room is **occupied and dark**, and the fan on only when it is **occupied and hot**.

## Folder layout

```
arduino/      firmware + one test sketch per component
api/          YOLOv8n detector, FastAPI service, api_client.py, live webcam test
controller/   main.py, fusion logic, Arduino link, SQLite logger, config.json
dashboard/    Streamlit + Plotly dashboard               (Week 4)
tests/        serial_test.py, webcam_test.py, test_decision.py, show_db.py
logs/         SQLite database and CSV exports
docs/         step-by-step guides and report material
```

## Roadmap

| Week | Goal | Done when |
|---|---|---|
| **1** | Wire every part, test each one, write the firmware | `tests/serial_test.py` prints ALL TESTS PASSED. Guide: [docs/WEEK1_GUIDE.md](docs/WEEK1_GUIDE.md) |
| **2** | YOLOv8n person detection, FastAPI `/detect` + `/health`, `api_client.py` | client sends a photo and gets a person count back as JSON. Guide: [docs/WEEK2_GUIDE.md](docs/WEEK2_GUIDE.md) |
| **3** | Controller: camera → API → fusion rule → commands to Arduino, SQLite `readings` + `events`, `config.json` | covering the LDR with someone in view turns the LEDs on within 2 s. Guide: [docs/WEEK3_GUIDE.md](docs/WEEK3_GUIDE.md) |
| 4 | Streamlit dashboard: live page + history charts | dashboard refreshes every 2 s and shows 2+ charts from SQLite |
| 5 | Failure handling (unplug, API down, bad DHT), PyInstaller `.exe`, test plan + measurements | every row of the proposal's test table passes |
| 6 | Report, slides, sample logs, demo | submitted |

## Arduino serial protocol (summary)

- Arduino → PC, every 1 s: `{"ldr":312,"temp":29.1,"hum":54,"light":0,"fan":0,"hb":1}`
- PC → Arduino: `L1` `L0` `F1` `F0` (ACKed as `{"ack":"L1",...}`) and `H` (heartbeat)
- No command for 5 s → lights and fan off, red LED on.

Full details are in the comment at the top of `arduino/smart_classroom/smart_classroom.ino`.

## Setup (Windows)

```
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
