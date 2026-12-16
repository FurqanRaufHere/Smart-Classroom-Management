"""
Person detector shared by the live webcam script and the FastAPI service.

Uses YOLOv8n pretrained on COCO and keeps only class 0 ("person").
The first run downloads yolov8n.pt (about 6 MB) automatically.
"""
import time

import numpy as np
from ultralytics import YOLO

PERSON_CLASS = 0


class PersonDetector:
    def __init__(self, model_path="yolov8n.pt", conf=0.5, imgsz=640):
        self.model = YOLO(model_path)
        self.model_name = model_path.replace(".pt", "")
        self.conf = conf
        self.imgsz = imgsz
        # warm-up: the very first prediction is slow (several seconds) while
        # PyTorch sets itself up, so do it now instead of on the first real frame
        self.detect(np.zeros((480, 640, 3), dtype=np.uint8))

    def detect(self, frame):
        """frame: a BGR image (numpy array from OpenCV).

        Returns {"person_count": 2,
                 "detections": [{"bbox": [x1, y1, x2, y2], "confidence": 0.87}, ...],
                 "inference_ms": 74}
        """
        start = time.perf_counter()
        result = self.model.predict(
            frame,
            classes=[PERSON_CLASS],
            conf=self.conf,
            imgsz=self.imgsz,
            verbose=False,
        )[0]
        inference_ms = (time.perf_counter() - start) * 1000

        detections = []
        for box in result.boxes:
            x1, y1, x2, y2 = (int(v) for v in box.xyxy[0].tolist())
            detections.append({"bbox": [x1, y1, x2, y2],
                               "confidence": round(float(box.conf[0]), 2)})

        return {
            "person_count": len(detections),
            "detections": detections,
            "inference_ms": round(inference_ms),
        }
