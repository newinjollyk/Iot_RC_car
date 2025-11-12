#!/usr/bin/env python3
import asyncio, json, time, signal, sys
import board, busio
from adafruit_pca9685 import PCA9685
import websockets

# ---------------- Configuration ----------------
WS_HOST, WS_PORT = "0.0.0.0", 8675

# PCA9685 channels
CH_ESC   = 4     # ESC signal
CH_STEER = 0     # Steering servo

# PWM frequency
PWM_FREQ = 50    # 50 Hz = 20 ms period
PERIOD_US = 1_000_000 / PWM_FREQ  # 20_000 us

# Steering limits (ms) ? tune as needed
STEER_L_US, STEER_C_US, STEER_R_US = 500, 1000, 1500

# ---- ESC thresholds (ms ----
# Your measurements: reverse engages <1650, forward >1850, neutral ~1750
ESC_NEU_US       = 1750
DEADBAND_LOW_US  = 1650
DEADBAND_HIGH_US = 1860
REV_MIN_US       = 1500   # safe reverse low (tune to your ESC)
FWD_MAX_US       = 2000   # safe forward high (tune to your ESC)

# Ramping / behavior
RAMP_STEP_US   = 20       # small smooth step size per apply (10?30 is typical)
ZERO_HYST_PCT  = 5.0      # % throttle around zero treated as neutral
ARM_TIME_S     = 1.0      # neutral hold on startup to arm ESC

WATCHDOG_SEC = 0.3
# ------------------------------------------------

# --- PCA9685 setup ---
i2c = busio.I2C(board.SCL, board.SDA)
pca = PCA9685(i2c)
pca.frequency = PWM_FREQ

def us_to_duty_cycle(us: int) -> int:
    duty = int((us / PERIOD_US) * 0xFFFF)
    return max(0, min(0xFFFF, duty))

def set_channel_us(ch: int, us: int):
    pca.channels[ch].duty_cycle = us_to_duty_cycle(us)

def clamp(v, lo, hi):
    return max(lo, min(v, hi))

# --- Mapping functions ---
def pct_to_steer_us(pct):
    pct = clamp(pct, -100, 100)
    if pct >= 0:
        return int(STEER_C_US + (STEER_R_US - STEER_C_US) * (pct / 100.0))
    else:
        return int(STEER_C_US - (STEER_C_US - STEER_L_US) * (-pct / 100.0))

def _curve(x: float) -> float:
    """Nonlinear curve for better low-speed resolution (0..1)."""
    # try x**2 for gentler, x**3 for more precision near zero
    return x**3

def pct_to_esc_target_us(pct: float) -> int:
    """
    Map throttle % [-100..100] to target pulse (ms) skipping the deadband.
    ZERO_HYST_PCT around 0 goes to true neutral (1750).
    >0 ? map to [DEADBAND_HIGH .. FWD_MAX_US]
    <0 ? map to [REV_MIN_US .. DEADBAND_LOW]
    """
    pct = clamp(pct, -100, 100)
    if abs(pct) < ZERO_HYST_PCT:
        return ESC_NEU_US

    if pct > 0:
        # map (ZERO_HYST..100) -> (DEADBAND_HIGH..FWD_MAX_US)
        x = (pct - ZERO_HYST_PCT) / (100.0 - ZERO_HYST_PCT)
        x = clamp(x, 0.0, 1.0)
        return int(DEADBAND_HIGH_US + (FWD_MAX_US - DEADBAND_HIGH_US) * _curve(x))
    else:
        # map (-ZERO_HYST..-100) -> (DEADBAND_LOW..REV_MIN_US) descending
        x = ((-pct) - ZERO_HYST_PCT) / (100.0 - ZERO_HYST_PCT)
        x = clamp(x, 0.0, 1.0)
        return int(DEADBAND_LOW_US - (DEADBAND_LOW_US - REV_MIN_US) * _curve(x))
# --- Control state ---
throttle_pct, steer_pct = 0.0, 0.0
last_cmd_time = time.time()
_last_esc_us  = ESC_NEU_US  # remembered for smooth ramping

def _jump_over_deadband(prev_us: int, target_us: int) -> int:
    """
    If crossing from reverse-range to forward-range (or vice versa),
    hop once across the deadband so motion begins immediately.
    """
    # Coming from reverse (<1650) and going forward (>1750) ? jump above 1850
    if prev_us < DEADBAND_LOW_US and target_us > ESC_NEU_US:
        return DEADBAND_HIGH_US + 5
    # Coming from forward (>1850) and going reverse (<1750) ? jump below 1650
    if prev_us > DEADBAND_HIGH_US and target_us < ESC_NEU_US:
        return DEADBAND_LOW_US - 5
    return prev_us

def _ramp_us(prev_us: int, target_us: int, step_us: int) -> int:
    if abs(target_us - prev_us) <= step_us:
        return target_us
    return prev_us + step_us if target_us > prev_us else prev_us - step_us

def apply_outputs():
    global _last_esc_us
    esc_target = pct_to_esc_target_us(throttle_pct)
    steer_us   = pct_to_steer_us(steer_pct)

    # one-time hop over deadband when crossing through neutral
    esc_start = _jump_over_deadband(_last_esc_us, esc_target)

    # smooth ramp in active band
    _last_esc_us = _ramp_us(esc_start, esc_target, RAMP_STEP_US)

    set_channel_us(CH_ESC, _last_esc_us)
    set_channel_us(CH_STEER, steer_us)
    print(f"[CTRL] throttle={throttle_pct:5.1f}% ? {esc_target} us (out:{_last_esc_us}) | "
          f"steer={steer_pct:5.1f}% ? {steer_us} us")

# ---- Safe arming on startup ----
set_channel_us(CH_ESC, ESC_NEU_US)
set_channel_us(CH_STEER, STEER_C_US)
time.sleep(ARM_TIME_S)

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
    signal.signal(signal.SIGINT,  cleanup)
    signal.signal(signal.SIGTERM, cleanup)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        cleanup()
