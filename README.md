# IoT RC Car — Raspberry Pi + Tailscale Remote Control

A fully internet-controlled RC car built using:
- Raspberry Pi 5  
- PCA9685 PWM controller  
- BLDC motor + ESC  
- Modified 5-wire → 3-wire steering servo  
- USB webcam (MJPEG)  
- Tailscale VPN for global secure access  
- WebSocket control + Flask MJPEG streaming  

Control the car from **anywhere in the world** using either a laptop browser or a mobile-friendly HTML interface.

---

##  Features

- **Real-time MJPEG video streaming** (800×600 @ 24 FPS)
- **Full throttle + steering control** via WebSockets
- **ESC deadband elimination & smooth ramping**
- **Mobile touch UI** (Forward / Back / Left / Right)
- **Laptop UI** (keyboard + sliders)
- **Autostart with systemd** for plug-and-play usage
- **Secure remote access** through Tailscale VPN

---

## 📁 Repository Structure

IoT_RC_car/

├── rc_car.py # WebSocket control (PCA9685 → ESC/Servo)  inside Rasp Pi and make it autostart

├── video_server.py # Flask MJPEG streamer (port 5000)   inside Rasp Pi and make it autostart

├── RC_Laptop.html # Desktop control UI                  open it in Laptop - just open and edit the ip address from                                                     talescale for Pi

├── Rc_mobile.html # Mobile-friendly control UI          inside Rasp Pi and make it autostart


---

##  How It Works

### 1. **Motor & Steering Control (rc_car.py)**
- Opens a WebSocket server on port **8675**
- Receives throttle + steering values from the HTML clients
- Converts percentage commands → microseconds
- Sends PWM signals to:
  - **ESC** (BLDC motor)
  - **Steering servo**
- ESC deadband is automatically skipped for smooth driving

### 2. **Video Streaming (video_server.py)**
- Captures MJPEG from a USB webcam  
- Streams it via Flask at:


### 3. **Web Interfaces**
- Laptop version (with sliders + keyboard control)
- Mobile version (large touch buttons for F/B/L/R)

Both send WebSocket commands to the Pi and display the live video feed.

### 4. **Remote Access via Tailscale**
- Tailscale assigns a private secure IP (e.g., `100.x.x.x`)
- The car can be controlled **from anywhere** as long as both devices are logged into Tailscale

---

## 🛠️ Installation

Install required packages:

```bash
pip install flask websockets adafruit-circuitpython-pca9685 adafruit-blinka
sudo apt install python3-opencv
```
## Autostart (systemd)

The project includes three recommended services:

-rc_car.service – Motor & steering WebSocket server

-video-server.service – MJPEG camera stream

-rc_web.service – Serves HTML UI on port 8000


```bash
sudo systemctl enable rc_car.service
sudo systemctl enable video-server.service
sudo systemctl enable rc_web.service
```

## Adjusting Video Quality

In video_server.py, edit:

```bash
WIDTH = 800
HEIGHT = 600
FPS = 24
JPEG_QUALITY = 90
```
| Resolution | FPS   | Notes                 |
| ---------- | ----- | --------------------- |
| 640×480    | 30    | Smooth, low bandwidth |
| 800×600    | 24    | ⭐ Best balance        |
| 1280×720   | 10–20 | HD, more lag          |

## Mobile UI (Rc_mobile.html)

The mobile UI includes:

- Large transparent buttons
- Touch-friendly F/B/L/R controls
- HUD showing throttle + steering
- Live video embedded
- Auto reconnect WebSocket
- Designed for Android/iPhone over Tailscale.

# How to Run the RC Car on PC & Mobile

- create a talescale account and open it in laptop, pi and mobile to add these devices to talescale network.

## Using the RC Car From a Laptop (PC)

- Just run the RC_Laptop.html . enure that the html code has the right IP address of the pi in talescale.

## Using the RC Car From Your Mobile Phone

- Use the link below in the mobile web browser

```bash
http://<PI_TAILSCALE_IP>:8000/Rc_mobile.html
```
## Summary

This project transforms a standard RC car into a fully IoT-enabled robotic platform featuring:

- Real-time camera view
- global remote control
- Smooth and precise motor control
- Mobile + desktop UIs
- Automatic startup for field usage
- Extensible design for future robotics work


