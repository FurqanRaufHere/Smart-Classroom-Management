"""
Step 1 of Week 2: is the webcam working? (no AI yet)

    python tests/webcam_test.py             # camera 0 (usually the laptop camera)
    python tests/webcam_test.py --camera 1  # try the next one

A window shows the live video. Press q (with the video window selected) to quit.
"""
import argparse
import sys
import time

import cv2

ap = argparse.ArgumentParser()
ap.add_argument("--camera", type=int, default=0)
args = ap.parse_args()

backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
cap = cv2.VideoCapture(args.camera, backend)
if not cap.isOpened():
    sys.exit(f"Could not open camera {args.camera}. Close Zoom/Teams/Camera app and try --camera 1.")

ok, frame = cap.read()
if not ok:
    sys.exit("Camera opened but gave no picture. Check the privacy shutter / camera permission.")
print(f"Camera {args.camera} works: {frame.shape[1]}x{frame.shape[0]} pixels. Press q to quit.")

frames, t0 = 0, time.time()
while True:
    ok, frame = cap.read()
    if not ok:
        break
    frames += 1
    fps = frames / (time.time() - t0)
    cv2.putText(frame, f"{fps:.0f} FPS", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
    cv2.imshow("Webcam test (press q to quit)", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
