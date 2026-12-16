"""
FastAPI inference service for the Smart Classroom.

Start it (from the api folder, with the venv active):
    python main.py
or
    uvicorn main:app --host 127.0.0.1 --port 8000

Then open http://127.0.0.1:8000/docs in a browser to try it by hand.

Endpoints
    GET  /health  -> {"status": "ok", "model": "yolov8n"}
    POST /detect  -> send an image file (form field "file"), get back
                     {"person_count": 2,
                      "detections": [{"bbox": [x1, y1, x2, y2], "confidence": 0.87}],
                      "inference_ms": 74}
"""
import cv2
import numpy as np
import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile

from detector import PersonDetector

MODEL_PATH = "yolov8n.pt"
CONFIDENCE = 0.5      # proposal: count a person only if confidence >= 0.5
IMAGE_SIZE = 640      # drop to 416 if inference is too slow on the demo laptop

app = FastAPI(title="Smart Classroom person detection API")
detector = PersonDetector(MODEL_PATH, conf=CONFIDENCE, imgsz=IMAGE_SIZE)


@app.get("/health")
def health():
    return {"status": "ok", "model": detector.model_name}


@app.post("/detect")
def detect(file: UploadFile = File(...)):
    data = file.file.read()
    frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise HTTPException(status_code=400, detail="Could not read the image. Send a JPG or PNG.")
    return detector.detect(frame)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
