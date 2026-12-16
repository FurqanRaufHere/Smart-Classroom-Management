"""Webcam capture + calls to the detection API (api/main.py)."""
import sys
import time

import cv2
import requests

CAMERA_RETRY_SECONDS = 2.0


class Camera:
    def __init__(self, index=0, log=print):
        self.index = index
        self.log = log
        self.cap = None
        self.next_try = 0.0
        self.warned = False

    def read(self):
        """Returns a frame, or None if the camera isn't available right now."""
        if self.cap is None:
            if time.time() < self.next_try:
                return None
            backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
            cap = cv2.VideoCapture(self.index, backend)
            if not cap.isOpened():
                self.next_try = time.time() + CAMERA_RETRY_SECONDS
                if not self.warned:
                    self.log(f"[camera] camera {self.index} not found, retrying every 2 s")
                    self.warned = True
                return None
            self.cap = cap
            self.warned = False
            self.log(f"[camera] camera {self.index} opened")
        ok, frame = self.cap.read()
        if not ok:
            self.log("[camera] lost the camera, reopening")
            self.release()
            return None
        return frame

    def release(self):
        if self.cap is not None:
            self.cap.release()
        self.cap = None


class DetectorClient:
    def __init__(self, url, timeout=2.0, log=print):
        self.url = url.rstrip("/")
        self.timeout = timeout
        self.log = log
        self.was_ok = None
        self.session = requests.Session()

    def detect(self, frame):
        """Returns the API's JSON dict, or None if the API didn't answer."""
        ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if not ok:
            return None
        try:
            r = self.session.post(f"{self.url}/detect",
                                  files={"file": ("frame.jpg", jpg.tobytes(), "image/jpeg")},
                                  timeout=self.timeout)
            r.raise_for_status()
            result = r.json()
        except (requests.RequestException, ValueError) as e:
            if self.was_ok is not False:
                self.log(f"[api] no answer from {self.url} ({type(e).__name__}). "
                         "Is 'python main.py' running in the api folder?")
            self.was_ok = False
            return None
        if self.was_ok is not True:
            self.log(f"[api] connected to {self.url}")
        self.was_ok = True
        return result
