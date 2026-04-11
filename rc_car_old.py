#!/usr/bin/env python3
import asyncio, json, time, signal, sys
import RPi.GPIO as GPIO
import websockets  # install via: sudo apt install -y python3-websockets

WS_HOST, WS_PORT = "0.0.0.0", 8675

PIN_ESC, PIN_STEER = 13, 12
FREQ_HZ, PERIOD_US = 50, 20000

# Steering: left=600, center=900, right=1200 (ms)
STEER_L_US, STEER_C_US, STEER_R_US = 600, 900, 1200

# ESC: neutral=1500; fwd starts~1650, faster~1800; reverse~1450; 1100 same as 1450 for you
#ESC_MIN_US, ESC_MAX_US = 1100, 1900
#ESC_NEU_US, ESC_REV_US, ESC_FWD1_US, ESC_FWD2_US = 1500, 1450, 1650, 1800
ESC_NEU_US = 1500
ESC_FWD_MAX = 1650
ESC_REV_MAX = 1400

WATCHDOG_SEC = 0.7

def clamp(v, lo, hi): return lo if v < lo else hi if v > hi else v
def us_to_duty(us):   return (us / PERIOD_US) * 100.0

GPIO.setmode(GPIO.BCM)
GPIO.setup(PIN_ESC, GPIO.OUT)
GPIO.setup(PIN_STEER, GPIO.OUT)
pwm_esc = GPIO.PWM(PIN_ESC, FREQ_HZ); pwm_st = GPIO.PWM(PIN_STEER, FREQ_HZ)
pwm_esc.start(0); pwm_st.start(0)

def set_esc_us(us):   pwm_esc.ChangeDutyCycle(us_to_duty(clamp(us, ESC_REV_MAX, ESC_FWD_MAX)))
def set_steer_us(us): pwm_st.ChangeDutyCycle(us_to_duty(clamp(us, STEER_L_US, STEER_R_US)))

def pct_to_steer_us(p):
    p = clamp(p, -100, 100)
    if p >= 0:  return int(STEER_C_US + (STEER_R_US - STEER_C_US) * (p/100.0))
    else:       return int(STEER_C_US - (STEER_C_US - STEER_L_US) * (-p/100.0))
    
def pct_to_esc_us(p):
    p = clamp(p, -100, 100)

    if p > 0:
        # forward: 0..100% ? 1500..1700 ms
        return int(ESC_NEU_US + (p/100.0) * (ESC_FWD_MAX - ESC_NEU_US))
    elif p < 0:
        # reverse: -100..0% ? 1300..1500 ms
        return int(ESC_NEU_US + (p/100.0) * (ESC_NEU_US - ESC_REV_MAX))
    else:
        return ESC_NEU_US
            
'''
def pct_to_esc_us(p):
    p = clamp(p, -100, 100)
    if p > 0:
        us = int(ESC_NEU_US + (p/100.0) * (ESC_FWD2_US - ESC_NEU_US))  # 1500..1800
        return max(us, ESC_FWD1_US)  # don?t go below start threshold
    if p < 0:
        us = int(ESC_NEU_US + (p/100.0) * (ESC_NEU_US - ESC_MIN_US))   # 1500..1100
        return min(us, ESC_REV_US)   # your reverse behaves like 1450 downwards
    return ESC_NEU_US
    '''

throttle_pct, steer_pct = 0.0, 0.0
last_cmd_time = time.time()


# safe start
def apply_outputs():
    esc_us = pct_to_esc_us(throttle_pct)
    steer_us = pct_to_steer_us(steer_pct)
    print(f"[CTRL] throttle={throttle_pct}% ? {esc_us}us | steer={steer_pct}% ? {steer_us}us")
    set_esc_us(esc_us)
    set_steer_us(steer_us)
    
apply_outputs()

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
        set_esc_us(ESC_NEU_US); set_steer_us(STEER_C_US); time.sleep(0.2)
        pwm_esc.ChangeDutyCycle(0); pwm_st.ChangeDutyCycle(0)
        pwm_esc.stop(); pwm_st.stop(); GPIO.cleanup()
    finally:
        sys.exit(0)

if __name__ == "__main__":
    signal.signal(signal.SIGINT, cleanup); signal.signal(signal.SIGTERM, cleanup)
    try: asyncio.run(main())
    except KeyboardInterrupt: cleanup()

