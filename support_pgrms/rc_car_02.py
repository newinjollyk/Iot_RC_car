#!/usr/bin/env python3
import asyncio, json, time, signal, sys
import board, busio
from adafruit_pca9685 import PCA9685
import websockets  # sudo apt install -y python3-websockets

# ---------------- Configuration ----------------
WS_HOST, WS_PORT = "0.0.0.0", 8675

# PCA9685 channels
CH_ESC = 4       # ESC signal on channel 4
CH_STEER = 0     # Steering servo on channel 0

# PWM frequency
PWM_FREQ = 50    # 50 Hz = 20 ms period

# Steering: left=600 us, center=900 us, right=1200 us
STEER_L_US, STEER_C_US, STEER_R_US = 500, 1000, 1500

# ESC mapping: reverse=1400 us, neutral=1500 us, forward=1650 us
ESC_REV_US, ESC_NEU_US, ESC_FWD_US = 1600, 1750, 1900

WATCHDOG_SEC = 0.7
PERIOD_US = 1_000_000 / PWM_FREQ  # 20 000 us
# ------------------------------------------------

# --- PCA9685 setup ---
i2c = busio.I2C(board.SCL, board.SDA)
pca = PCA9685(i2c)
pca.frequency = PWM_FREQ

def us_to_duty_cycle(us):
    """Convert microseconds to 16-bit duty cycle (0?65535)."""
    duty = int((us / PERIOD_US) * 0xFFFF)
    return max(0, min(0xFFFF, duty))

def set_channel_us(ch, us):
    pca.channels[ch].duty_cycle = us_to_duty_cycle(us)

def clamp(v, lo, hi):
    return max(lo, min(v, hi))

# --- Mapping functions ---
def pct_to_steer_us(p):
    p = clamp(p, -100, 100)
    if p >= 0:
        return int(STEER_C_US + (STEER_R_US - STEER_C_US) * (p / 100.0))
    else:
        return int(STEER_C_US - (STEER_C_US - STEER_L_US) * (-p / 100.0))

def pct_to_esc_us(p):
    p = clamp(p, -100, 100)
    if p > 0:
        # 0 ? 100%  ? 1500 ? 1650 us
        return int(ESC_NEU_US + (p / 100.0) * (ESC_FWD_US - ESC_NEU_US))
    elif p < 0:
        # ?100 ? 0% ? 1400 ? 1500 us
        return int(ESC_NEU_US + (p / 100.0) * (ESC_NEU_US - ESC_REV_US))
    else:
        return ESC_NEU_US

# --- Control state ---
throttle_pct, steer_pct = 0.0, 0.0
last_cmd_time = time.time()

def apply_outputs():
    esc_us = pct_to_esc_us(throttle_pct)
    steer_us = pct_to_steer_us(steer_pct)
    set_channel_us(CH_ESC, esc_us)
    set_channel_us(CH_STEER, steer_us)
    print(f"[CTRL] throttle={throttle_pct}% ? {esc_us} us | steer={steer_pct}% ? {steer_us} us")

# Safe neutral on startup
apply_outputs()

# --- WebSocket handlers ---
async def ws_handler(ws):
    global throttle_pct, steer_pct, last_cmd_time
    await ws.send(json.dumps({"ok": True, "msg": "connected"}))
    try:
        async for msg in ws:
            try:
                d = json.loads(msg)
                if "throttle" in d: throttle_pct = clamp(float(d["throttle"]), -100, 100)
                if "steer"    in d: steer_pct    = clamp(float(d["steer"]),    -100, 100)
            except Exception:
                k = str(msg).strip().upper()
                if   k == "UP":    throttle_pct = clamp(throttle_pct + 10, -100, 100)
                elif k == "DOWN":  throttle_pct = clamp(throttle_pct - 10, -100, 100)
                elif k == "LEFT":  steer_pct    = clamp(steer_pct - 10, -100, 100)
                elif k == "RIGHT": steer_pct    = clamp(steer_pct + 10, -100, 100)
                elif k == "SPACE": throttle_pct = -30
                elif k == "N":     throttle_pct, steer_pct = 0, 0
            last_cmd_time = time.time()
            apply_outputs()
            await ws.send(json.dumps({"ok": True, "throttle": throttle_pct, "steer": steer_pct}))
    except websockets.ConnectionClosed:
        pass

async def watchdog():
    global throttle_pct, steer_pct, last_cmd_time
    while True:
        await asyncio.sleep(0.1)
        if time.time() - last_cmd_time > WATCHDOG_SEC:
            throttle_pct, steer_pct = 0, 0
            apply_outputs()
            last_cmd_time = time.time()

async def main():
    async with websockets.serve(ws_handler, WS_HOST, WS_PORT, ping_interval=20, ping_timeout=20):
        await watchdog()

def cleanup(*_):
    try:
        set_channel_us(CH_ESC, ESC_NEU_US)
        set_channel_us(CH_STEER, STEER_C_US)
        time.sleep(0.2)
        pca.deinit()
    finally:
        sys.exit(0)

if __name__ == "__main__":
    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        cleanup()
# --- WebSocket handlers ---
async def ws_handler(ws):
    global throttle_pct, steer_pct, last_cmd_time
    await ws.send(json.dumps({"ok": True, "msg": "connected"}))
    try:
        async for msg in ws:
            try:
                d = json.loads(msg)
                if "throttle" in d:
                    throttle_pct = clamp(float(d["throttle"]), -100, 100)
                if "steer" in d:
                    steer_pct = clamp(float(d["steer"]), -100, 100)
            except Exception:
                k = str(msg).strip().upper()
                if k == "UP":
                    throttle_pct = clamp(throttle_pct + 10, -100, 100)
                elif k == "DOWN":
                    throttle_pct = clamp(throttle_pct - 10, -100, 100)
                elif k == "LEFT":
                    steer_pct = clamp(steer_pct - 10, -100, 100)
                elif k == "RIGHT":
                    steer_pct = clamp(steer_pct + 10, -100, 100)
                elif k == "SPACE":
                    throttle_pct = -30
                elif k == "N":
                    throttle_pct, steer_pct = 0, 0
            last_cmd_time = time.time()
            apply_outputs()
            await ws.send(json.dumps({"ok": True, "throttle": throttle_pct, "steer": steer_pct}))
    except websockets.ConnectionClosed:
        pass

async def watchdog():
    global throttle_pct, steer_pct, last_cmd_time
    while True:
        await asyncio.sleep(0.1)
        if time.time() - last_cmd_time > WATCHDOG_SEC:
            throttle_pct, steer_pct = 0, 0
            apply_outputs()
            last_cmd_time = time.time()

async def main():
    async with websockets.serve(ws_handler, WS_HOST, WS_PORT, ping_interval=20, ping_timeout=20):
        await watchdog()

def cleanup(*_):
    try:
        set_channel_us(CH_ESC, ESC_NEU_US)
        set_channel_us(CH_STEER, STEER_C_US)
        time.sleep(0.2)
        pca.deinit()
    finally:
        sys.exit(0)

if __name__ == "__main__":
    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        cleanup()
