# Deployment Guide (packaging the controller as a .exe)

This explains how to turn the **controller** into a single Windows program
(`SmartClassroom.exe`) that runs without opening VS Code or typing Python
commands. It also shows how to start the whole system in one click.

> The **detection API stays as `python main.py`**. It uses YOLO / PyTorch,
> which is very large, so we don't package it into an .exe. Only the
> controller is packaged.

---

## What you get

```
dist\
  SmartClassroom.exe     <- the controller, as one file
  config.json            <- settings (copied here by build.bat; edit freely)
  logs\                  <- the database is created here the first time it runs
    smart_classroom.db
```

The .exe reads **config.json from the folder it sits in**, and writes its
database to a **logs\ folder next to itself**. You can edit `config.json`
after building — no rebuild needed.

---

## 1. Build it (one command)

From the project root (`E:\smart-classroom-week2\smart-classroom`):

```
build.bat
```

That runs PyInstaller with `SmartClassroom.spec` and then copies `config.json`
next to the new .exe. When it finishes you'll have `dist\SmartClassroom.exe`.

If `build.bat` says PyInstaller is missing:

```
pip install -r requirements.txt
```

(You can also build by hand with: `pyinstaller SmartClassroom.spec --noconfirm --clean`.)

**Build size:** `SmartClassroom.exe` is about **70 MB** (it bundles OpenCV,
NumPy, requests and pyserial). The first launch is a little slow because the
single file unpacks itself to a temp folder; after that it's quick.

---

## 2. What to copy to the demo machine

If you run it on the **same** PC you built on, everything is already in `dist\`.

To run it on **another** Windows PC (no Python needed there), copy:

- `SmartClassroom.exe`
- `config.json`  (edit it for that PC — see below)

into the same folder. The `logs\` folder is created automatically on first run.
You still need to run the **API** (`python main.py`) somewhere the controller
can reach — by default the same PC at `http://127.0.0.1:8000`.

---

## 3. Run it

**Option A — one click (recommended):** from the project root run

```
start_all.bat
```

This opens three windows: the API, the controller (it uses
`dist\SmartClassroom.exe` if you've built it, otherwise `python main.py`), and
the Streamlit dashboard.

**Option B — by hand:**
1. Terminal 1: `cd api` then `python main.py` (wait for "Uvicorn running").
2. Double-click `dist\SmartClassroom.exe` (or run it from a terminal to watch
   the logs).
3. Terminal 3: `streamlit run dashboard\app.py`.

> **Note on the dashboard's database:** the .exe writes to `dist\logs\`, but
> the dashboard looks in the project-root `logs\` by default. `start_all.bat`
> handles this for you. If you start the dashboard by hand while using the
> .exe, point it at the right file first:
> ```
> set SMART_CLASSROOM_DB=%CD%\dist\logs\smart_classroom.db
> streamlit run dashboard\app.py
> ```

Before the config.json you edit:

| Setting | Set it to |
|---|---|
| `serial_port` | the Arduino's COM port on that PC (e.g. `COM15`, or `auto`) |
| `camera_index` | the webcam that worked in `tests\webcam_test.py` (0, 1, ...) |
| `api_url` | where the API runs (default `http://127.0.0.1:8000`) |
| `temp_hot_at` / `temp_cool_below` | about 2 °C apart, around the room temperature |

---

## 4. Troubleshooting

| Problem | Fix |
|---|---|
| **`could not open port 'COMxx'`** | The port is wrong or busy. Close the Arduino Serial Monitor and any other running controller/`serial_test.py`. Check the port in Device Manager and set `serial_port` in `config.json`. |
| **Controller says the API isn't answering** | The API isn't running. Start it: `cd api` then `python main.py`, and wait for "Uvicorn running on http://127.0.0.1:8000". |
| **`[camera] camera 0 not found`** | Another app is using the webcam, or it's a different index. Close other camera apps or set `camera_index` to 1 in `config.json`. |
| **Windows SmartScreen warns about the .exe** | It's unsigned (normal for a student build). Click **More info -> Run anyway**. |
| **Antivirus flags the .exe** | PyInstaller one-file builds are sometimes falsely flagged. Allow it, or build/run on your own machine. |
| **`config.json not found, using defaults`** | `config.json` isn't next to the .exe. Copy `controller\config.json` into the same folder as `SmartClassroom.exe` (build.bat does this for `dist\`). |
| **Database/logs not appearing** | The controller writes to a `logs\` folder next to the .exe. Make sure that folder is writable (don't run it from a read-only location). |

---

## 5. Rebuilding after a code change

Any change to the controller's Python code needs a rebuild:

```
build.bat
```

Changes to `config.json` do **not** need a rebuild — just edit the copy next to
the .exe.
