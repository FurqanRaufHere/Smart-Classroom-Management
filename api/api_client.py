"""
Small client for the detection API (the demo script from the proposal).

Start the API first (python main.py in another terminal), then:
    python api_client.py --health               # is the API up?
    python api_client.py photo.jpg              # send a saved photo, print the JSON
    python api_client.py --webcam               # take one webcam photo and send it
    python api_client.py photo.jpg --repeat 50  # time 50 calls (NFR4: <= 500 ms each)
"""
import argparse
import json
import statistics
import sys
import time

import cv2
import requests

API_URL = "http://127.0.0.1:8000"


def grab_webcam_jpeg(camera_index=0):
    backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
    cap = cv2.VideoCapture(camera_index, backend)
    if not cap.isOpened():
        sys.exit(f"Could not open camera {camera_index}.")
    for _ in range(10):          # first frames are often dark while the camera adjusts
        ok, frame = cap.read()
    cap.release()
    if not ok:
        sys.exit("Camera opened but returned no frame.")
    ok, jpg = cv2.imencode(".jpg", frame)
    return jpg.tobytes()


def detect(jpeg_bytes, url):
    r = requests.post(f"{url}/detect",
                      files={"file": ("frame.jpg", jpeg_bytes, "image/jpeg")},
                      timeout=5)
    r.raise_for_status()
    return r.json()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image", nargs="?", help="path to a JPG/PNG")
    ap.add_argument("--webcam", action="store_true", help="use one webcam photo instead")
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--repeat", type=int, default=1, help="send N times and show timing")
    ap.add_argument("--url", default=API_URL)
    args = ap.parse_args()

    try:
        if args.health:
            print(json.dumps(requests.get(f"{args.url}/health", timeout=5).json(), indent=2))
            return

        if args.webcam:
            jpeg = grab_webcam_jpeg(args.camera)
        elif args.image:
            with open(args.image, "rb") as f:
                jpeg = f.read()
        else:
            ap.error("give an image path, --webcam or --health")

        times = []
        for _ in range(args.repeat):
            t0 = time.perf_counter()
            result = detect(jpeg, args.url)
            times.append((time.perf_counter() - t0) * 1000)

        print(json.dumps(result))
        print(f"\npeople found: {result['person_count']}   (YOLO took {result['inference_ms']} ms)")
        if args.repeat > 1:
            print(f"\n{args.repeat} calls: average {statistics.mean(times):.0f} ms, "
                  f"slowest {max(times):.0f} ms, "
                  f"under 500 ms: {sum(t <= 500 for t in times)}/{args.repeat}")
        else:
            print(f"round trip: {times[0]:.0f} ms")
    except requests.exceptions.HTTPError as e:
        sys.exit(f"The API refused the request: {e.response.status_code} {e.response.text}")
    except requests.exceptions.ConnectionError:
        sys.exit(f"Cannot reach the API at {args.url}. Is 'python main.py' running?")


if __name__ == "__main__":
    main()
