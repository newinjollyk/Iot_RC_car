#!/usr/bin/env python3
from picamera2 import Picamera2
import cv2
import time

# Initialize camera
picam2 = Picamera2()

# Configure camera
config = picam2.create_preview_configuration(
    main={"size": (640, 480)}
)

picam2.configure(config)
picam2.start()

time.sleep(1)  # warm-up

print("Press 'q' to quit")

while True:
    frame = picam2.capture_array()

    cv2.imshow("PiCam Test", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cv2.destroyAllWindows()
picam2.stop()