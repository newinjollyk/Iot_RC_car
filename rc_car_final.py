#!/usr/bin/env python3
import asyncio, json, time, signal, sys
import board, busio
from adafruit_pca9685 import PCA9685
import websockets

# ---------------- Configuration ----------------
WS_HOST, WS_PORT = "0.0.0.0", 8675

CH_ESC = 4
CH_STEER = 0

PWM_FREQ = 50

# Steering
STEER_L_US, STEER_C_US, STEER_R_US = 600, 900, 1200

# 🔥 ESC calibrated values
ESC_NEU_US = 1675

ESC_FWD_START = 1825
ESC_FWD_MAX   = 2000

ESC_REV_START = 1550
ESC_REV_MAX   = 1475

# 🔥 Forward gear limits
FWD_GEAR_LIMITS = {
    1: 1825,
    2: 1850,
    3: 1900,
    4: 1950,
    5: 2000
}

# 🔥 Reverse gear limits
REV_GEAR_LIMITS = {
    1: 1550,
    2: 1500
}

# 🔥 NEW: separate gear variables
fwd_gear = 3
rev_gear = 1

WATCHDOG_SEC = 0.7
PERIOD_US = 1_000_000 / PWM_FREQ
# ------------------------------------------------

# --- PCA9685 setup ---
i2c = busio.I2C(board.SCL, board.SDA)
pca = PCA9685(i2c)
pca.frequency = PWM_FREQ

def us_to_duty_cycle(us):
    duty = int((us / PERIOD_US) * 0xFFFF)
    return max(0, min(0xFFFF, duty))

def set_channel_us(ch, us):
    pca.channels[ch].duty_cycle = us_to_duty_cycle(us)

def clamp(v, lo, hi):
    return max(lo, min(v, hi))

# --- Steering ---
def pct_to_steer_us(p):
    p = clamp(p, -100, 100)
    if p >= 0:
        return int(STEER_C_US + (STEER_R_US - STEER_C_US) * (p / 100.0))
    else:
        return int(STEER_C_US - (STEER_C_US - STEER_L_US) * (-p / 100.0))

# --- ESC mapping with dual gear limits ---
def pct_to_esc_us(p):
    global fwd_gear, rev_gear

    p = clamp(p, -100, 100)

    # deadband
    if abs(p) < 5:
        return ESC_NEU_US

    if p > 0:
        # dead zone handling
        if p < 10:
            return ESC_NEU_US

        # rescale 10–100 → 0–1
        scaled = (p - 10) / 90.0

        max_us = FWD_GEAR_LIMITS.get(fwd_gear, ESC_FWD_MAX)

        return int(ESC_FWD_START + scaled * (max_us - ESC_FWD_START))

    else:
        max_rev_us = REV_GEAR_LIMITS.get(rev_gear, ESC_REV_START)
        return int(ESC_REV_START + (p / 100.0) * (ESC_REV_START - max_rev_us))

# --- Control state ---
throttle_pct, steer_pct = 0.0, 0.0
last_cmd_time = time.time()

def apply_outputs():
    esc_us = pct_to_esc_us(throttle_pct)
    steer_us = pct_to_steer_us(steer_pct)

    set_channel_us(CH_ESC, esc_us)
    set_channel_us(CH_STEER, steer_us)

    print(f"[CTRL] throttle={throttle_pct}% → {esc_us} us | steer={steer_pct}% → {steer_us} us | FWD={fwd_gear} REV={rev_gear}")

# Safe neutral on startup
set_channel_us(CH_ESC, ESC_NEU_US)
set_channel_us(CH_STEER, STEER_C_US)

# --- WebSocket handlers ---
async def ws_handler(ws):
    global throttle_pct, steer_pct, last_cmd_time, fwd_gear, rev_gear

    await ws.send(json.dumps({"ok": True, "msg": "connected"}))

    try:
        async for msg in ws:
            try:
                d = json.loads(msg)

                if "throttle" in d:
                    throttle_pct = clamp(float(d["throttle"]), -100, 100)

                if "steer" in d:
                    steer_pct = clamp(float(d["steer"]), -100, 100)

                # 🔥 NEW: separate gear control
                if "fwdGear" in d:
                    fwd_gear = int(d["fwdGear"])
                    print(f"[FWD GEAR] {fwd_gear}")

                if "revGear" in d:
                    rev_gear = int(d["revGear"])
                    print(f"[REV GEAR] {rev_gear}")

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

            await ws.send(json.dumps({
                "ok": True,
                "throttle": throttle_pct,
                "steer": steer_pct,
                "fwdGear": fwd_gear,
                "revGear": rev_gear
            }))

    except websockets.ConnectionClosed:
        pass

# --- Watchdog ---
async def watchdog():
    global throttle_pct, steer_pct, last_cmd_time
    while True:
        await asyncio.sleep(0.1)
        if time.time() - last_cmd_time > WATCHDOG_SEC:
            throttle_pct, steer_pct = 0, 0
            apply_outputs()
            last_cmd_time = time.time()

# --- Main ---
async def main():
    async with websockets.serve(ws_handler, WS_HOST, WS_PORT):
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