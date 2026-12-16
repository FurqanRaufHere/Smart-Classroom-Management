"""
Live YOLOv8n person detection on the webcam (no API yet).
This is the "does the AI see me?" test.

    python yolo_webcam.py             # default camera
    python yolo_webcam.py --camera 1  # try the next camera if 0 is wrong

A window shows green boxes around people, the person count and the
inference time. Press q (with the video window selected) to quit.
Frames are only shown, never saved.
"""
import argparse
import sys

import cv2

from detector import PersonDetector


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--conf", type=float, default=0.5)
    ap.add_argument("--imgsz", type=int, default=640)
    args = ap.parse_args()

    print("Loading YOLOv8n (downloads yolov8n.pt the first time)...")
    detector = PersonDetector("yolov8n.pt", conf=args.conf, imgsz=args.imgsz)

    backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
    cap = cv2.VideoCapture(args.camera, backend)
    if not cap.isOpened():
        sys.exit(f"Could not open camera {args.camera}. Try --camera 1.")

    times = []
    while True:
        ok, frame = cap.read()
        if not ok:
            print("No frame from camera.")
            break

        result = detector.detect(frame)
        times.append(result["inference_ms"])

        for det in result["detections"]:
            x1, y1, x2, y2 = det["bbox"]
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 200, 0), 2)
            cv2.putText(frame, f"person {det['confidence']:.2f}", (x1, max(y1 - 8, 15)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 0), 2)

        status = "OCCUPIED" if result["person_count"] > 0 else "EMPTY"
        cv2.putText(frame, f"People: {result['person_count']}  ({status})", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
        cv2.putText(frame, f"Inference: {result['inference_ms']} ms", (10, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

        cv2.imshow("YOLOv8n person detection (press q to quit)", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()
    if times:
        recent = times[-100:]
        print(f"Average inference over last {len(recent)} frames: "
              f"{sum(recent) / len(recent):.0f} ms (target <= 200 ms)")


if __name__ == "__main__":
    main()
