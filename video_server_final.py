#!/usr/bin/env python3
from flask import Flask, Response, make_response
import cv2, time, atexit

APP_HOST, APP_PORT = "0.0.0.0", 5000
CAM_INDEX = 0
WIDTH, HEIGHT = 320, 240
FPS = 24
JPEG_QUALITY = 100

app = Flask(__name__)

# --- Camera setup ---
cap = cv2.VideoCapture(CAM_INDEX, cv2.CAP_V4L2)

# Force the same settings that worked with ffplay
cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
cap.set(cv2.CAP_PROP_FPS, FPS)

# Force MJPG encoding (many USB cams require this)
fourcc = cv2.VideoWriter_fourcc(*'MJPG')
cap.set(cv2.CAP_PROP_FOURCC, fourcc)

enc = [int(cv2.IMWRITE_JPEG_QUALITY), JPEG_QUALITY]
delay = 1.0 / FPS

def mjpeg_generator():
    while True:
        ok, frame = cap.read()
        if not ok:
            time.sleep(0.05)
            continue
        ok, jpg = cv2.imencode(".jpg", frame, enc)
        if not ok:
            continue
        yield (b"--frame\r\n"
               b"Content-Type: image/jpeg\r\n\r\n" +
               jpg.tobytes() + b"\r\n")
        time.sleep(delay)

@app.route("/stream.mjpg")
def stream():
    return Response(
        mjpeg_generator(),
        mimetype="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"}
    )

@app.route("/")
def index():
    html = """<!doctype html><title>Pi Camera Stream</title>
    <h2>Raspberry Pi USB Camera</h2>
    <img src="/stream.mjpg" style="width:100%;max-width:800px;background:#000">"""
    r = make_response(html)
    r.headers["Content-Type"] = "text/html; charset=utf-8"
    return r

def cleanup():
    if cap.isOpened():
        cap.release()

atexit.register(cleanup)

if __name__ == "__main__":
    app.run(host=APP_HOST, port=APP_PORT, threaded=True)
