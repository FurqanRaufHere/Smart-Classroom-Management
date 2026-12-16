# Week 2 Guide: Webcam, YOLOv8n and the Detection API

By the end of this week the laptop webcam finds people, a small web service (FastAPI) answers "how many people are in this picture?", and `api_client.py` proves it works. No Arduino is needed this week, so you can unplug it.

Everything below is for **Windows**. Type the commands into **PowerShell** exactly as written. Lines starting with `#` are comments; don't type them.

---

## Step 0. Check Python

```
py --version
```
Any **Python 3.11, 3.12 or 3.13** works (3.13.7 is fine; everything here was tested on 3.13). If the command isn't found, install the latest 3.13 from python.org with **"Add python.exe to PATH"** ticked, then close and reopen PowerShell.

---

## Step 1. Make the project's Python environment (once)

A virtual environment ("venv") keeps this project's packages separate from everything else on the laptop.

```
# go to the project folder (change the path to wherever you unzipped it)
cd C:\Users\YOURNAME\Desktop\smart-classroom

# create the venv (only the first time)
py -m venv .venv

# switch it on (every time you open a new PowerShell)
.venv\Scripts\Activate.ps1
```

When it works, the prompt starts with `(.venv)`.

**If you get "running scripts is disabled on this system"**, run this once, answer `Y`, then try the activate line again:
```
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Now install everything for Weeks 1 and 2:
```
python -m pip install --upgrade pip
pip install -r requirements.txt
```

This downloads PyTorch, so it takes 5 to 15 minutes and roughly 1 GB. Let it finish. If it ends in a red error, copy the last 20 lines and send them to me.

**Remember:** every new PowerShell window needs `cd` into the folder and `.venv\Scripts\Activate.ps1` before running any script.

---

## Step 2. Is the webcam working? (no AI yet)

```
python tests\webcam_test.py
```

**Expected:** a window with your live video and an FPS number in green. Click the video window and press **q** to close it.

**If not:**
- "Could not open camera 0": close Zoom, Teams, the Windows Camera app, or anything else that might be using the camera, then try again. If you have a USB webcam plugged in, try `python tests\webcam_test.py --camera 1`.
- Black picture: check the laptop's privacy shutter or camera key (often F8/F10), and **Windows Settings > Privacy & security > Camera**, where "Let desktop apps access your camera" must be **On**.

---

## Step 3. Does YOLO see me?

```
cd api
python yolo_webcam.py
```

The first run downloads `yolov8n.pt` (about 6 MB) into the `api` folder. Loading takes 5 to 10 seconds (it does one warm-up run so the first real frame isn't slow), then a window opens.

**Expected:**
- A green box around you labelled `person 0.85` (or similar), with `People: 1 (OCCUPIED)` at the top left.
- Walk out of view: `People: 0 (EMPTY)`. Ask your partner to stand in too: `People: 2`.
- `Inference: ... ms` shows how long YOLO takes per frame. The proposal's target is **200 ms or less** on the laptop CPU.

When you press **q**, it prints the average inference time. **Write this number down**, since it's your NFR1 measurement.

**If it's slow** (well over 200 ms), try a smaller input size, which the proposal already lists as the fix:
```
python yolo_webcam.py --imgsz 416
```

Only people are detected (COCO class 0). Chairs, bags, etc. are ignored on purpose, and nothing is saved to disk.

---

## Step 4. Start the detection API

Stay in the `api` folder with the venv active:
```
python main.py
```

**Expected:** after a few seconds you see
```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

**Leave this window open.** The API runs as long as it's open; Ctrl+C stops it. If Windows Firewall pops up, you can click Cancel, because we only use it on this same laptop.

Try it in the browser:
- http://127.0.0.1:8000/health shows `{"status":"ok","model":"yolov8n"}`
- http://127.0.0.1:8000/docs is an automatic test page. Open **POST /detect**, click **Try it out**, choose a photo with people in it, and click **Execute**. You get the JSON answer below.

---

## Step 5. Call the API from Python (api_client.py)

Open a **second** PowerShell window, then:
```
cd C:\Users\YOURNAME\Desktop\smart-classroom
.venv\Scripts\Activate.ps1
cd api
```

Now try these one at a time:
```
# 1. is the API up?
python api_client.py --health

# 2. take one webcam photo and ask how many people are in it
python api_client.py --webcam

# 3. send a saved photo (put any photo with people into the api folder first)
python api_client.py classroom.jpg

# 4. time 50 calls for the report (NFR4: each should be 500 ms or less)
python api_client.py classroom.jpg --repeat 50
```

**Expected output for 2 or 3:**
```
{"person_count": 1, "detections": [{"bbox": [212, 88, 451, 479], "confidence": 0.89}], "inference_ms": 74}

people found: 1   (YOLO took 74 ms)
round trip: 89 ms
```
`bbox` is the box corners in pixels (left, top, right, bottom). The controller in Week 3 only really needs `person_count`. The boxes are for drawing on the dashboard.

**If you see "Cannot reach the API"**, the first window with `python main.py` isn't running, or it crashed (look at it for a red error).

**Camera busy?** Only one program can use the webcam at a time. Close `yolo_webcam.py` before running `api_client.py --webcam`.

---

## Week 2 done checklist

- [ ] `webcam_test.py` shows live video
- [ ] `yolo_webcam.py` draws a box around each person and counts correctly with 0, 1 and 2 people
- [ ] Average inference time written down (target 200 ms or less)
- [ ] `main.py` running and `/health` answers in the browser
- [ ] `api_client.py --webcam` returns the right person count
- [ ] `--repeat 50` timing written down (target 500 ms or less)
- [ ] A few test photos saved for the report (people at 1 m, 2 m, 4 m from the camera)
- [ ] Code committed to GitHub

Next week (Week 3), the controller ties it all together: it grabs webcam frames, asks this API how many people there are, reads the Arduino's sensors, applies "lights = occupied AND dark, fan = occupied AND hot", sends L1/F1 commands and logs everything to SQLite.
