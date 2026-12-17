# Smart Classroom Management

AI-316 AIPDD semester project, Air University (BS AI).
Syed Faraz Kashif (231163) and Muhammad Furqan Rauf (231185).

An occupancy-aware lighting and fan controller. A YOLOv8n model counts people from a webcam, an Arduino Uno reads light (LDR) and temperature (DHT11), and a Python controller turns the lights on only when the room is **occupied and dark**, and the fan on only when it is **occupied and hot**.

## Folder layout

```
arduino/            firmware + one test sketch per component
api/                YOLOv8n detector, FastAPI service, api_client.py, live webcam test
controller/         main.py, fusion logic, Arduino link, SQLite logger, config.json
dashboard/          Streamlit + Plotly dashboard (live monitor + history/analytics)
tests/              serial_test.py, webcam_test.py, test_decision.py,
                    test_reliability.py, show_db.py
logs/               SQLite database and CSV exports (not committed)
docs/               step-by-step guides and report material
SmartClassroom.spec PyInstaller recipe for the controller .exe
build.bat           build the controller into dist\SmartClassroom.exe
start_all.bat       open API + controller + dashboard in three windows
```

## Roadmap

| Week | Goal | Done when |
|---|---|---|
| **1** | Wire every part, test each one, write the firmware | `tests/serial_test.py` prints ALL TESTS PASSED. Guide: [docs/WEEK1_GUIDE.md](docs/WEEK1_GUIDE.md) |
| **2** | YOLOv8n person detection, FastAPI `/detect` + `/health`, `api_client.py` | client sends a photo and gets a person count back as JSON. Guide: [docs/WEEK2_GUIDE.md](docs/WEEK2_GUIDE.md) |
| **3** | Controller: camera → API → fusion rule → commands to Arduino, SQLite `readings` + `events`, `config.json` | covering the LDR with someone in view turns the LEDs on within 2 s. Guide: [docs/WEEK3_GUIDE.md](docs/WEEK3_GUIDE.md) |
| **4** | Streamlit dashboard (live + history/analytics), reliability (unplug / API down / bad DHT), PyInstaller `.exe` | dashboard refreshes every 2 s with 2+ charts; failure tests pass; `dist\SmartClassroom.exe` builds and runs. Failure tests: [docs/FAILURE_TESTS.md](docs/FAILURE_TESTS.md) · packaging: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) |
| 5 | Measurements + sample logs for the report | ACK latency table and energy-saved numbers exported from the dashboard |
| 6 | Report, slides, demo | submitted |

## Arduino serial protocol (summary)

- Arduino → PC, every 1 s: `{"ldr":312,"temp":29.1,"hum":54,"light":0,"fan":0,"hb":1}`
- PC → Arduino: `L1` `L0` `F1` `F0` (ACKed as `{"ack":"L1",...}`) and `H` (heartbeat)
- No command for 5 s → lights and fan off, red LED on.

Full details are in the comment at the top of `arduino/smart_classroom/smart_classroom.ino`.

## Setup (Windows)

Python 3.13 on Windows. Install the dependencies once:

```
pip install -r requirements.txt
```

(A virtual environment is optional: `py -m venv .venv` then
`.venv\Scripts\Activate.ps1` before the `pip install`.)

## How to run

You need the **API** and the **controller** running; the **dashboard** is
optional but recommended. The quickest way is to open all three at once from
the project root:

```
start_all.bat
```

Or start them by hand in separate terminals:

```
cd api          &&  python main.py           # 1. detection API  (wait for "Uvicorn running")
cd controller   &&  python main.py           # 2. controller     (camera + Arduino + rules)
streamlit run dashboard\app.py               # 3. dashboard      (http://localhost:8501)
```

Settings live in `controller\config.json` (COM port, camera index, thresholds,
device wattages).

### Package the controller as a .exe

```
build.bat            # produces dist\SmartClassroom.exe (+ config.json beside it)
```

Details and troubleshooting: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

### Tests

```
python tests\test_decision.py        # fusion-rule logic   (no hardware)
python tests\test_reliability.py     # failure-handling logic (no hardware)
```
