#!/usr/bin/env python3
import time
import sys
import board, busio
from adafruit_pca9685 import PCA9685

# ------------------- USER SETTINGS -------------------
ESC_CH         = 4        # PCA9685 channel connected to ESC signal
PWM_FREQ       = 50       # ESCs expect ~50 Hz
NEUTRAL_US     = 1750     # your known neutral
FWD_START_US   = 1780     # forward search starts a bit above neutral
FWD_MAX_US     = 2050     # upper bound for search (tune if needed)
REV_START_US   = 1720     # reverse search starts a bit below neutral
REV_MIN_US     = 1450     # lower bound for search (tune if needed)

COARSE_STEP_US = 20       # coarse step size
SETTLE_S       = 2     # wait after each change (motor/ESC settle)
ARM_S          = 1.0      # neutral hold to arm ESC safely
# -----------------------------------------------------

PERIOD_US = 1_000_000 / PWM_FREQ  # 20_000 us at 50 Hz

def us_to_duty(pulse_us):
    duty = int((pulse_us / PERIOD_US) * 0xFFFF)
    return max(0, min(0xFFFF, duty))

def set_us(pca, ch, pulse_us):
    pca.channels[ch].duty_cycle = us_to_duty(pulse_us)

def prompt(msg, default=None):
    try:
        s = input(msg).strip().lower()
        return s if s else default
    except EOFError:
        return default

def confirm_move(pulse_us):
    ans = prompt(f"  Moving at {pulse_us} us? (y/n/q): ", default="n")
    if ans == "q":
        print("  Aborted by user.")
        sys.exit(0)
    return ans == "y"

def refine_threshold(pca, ch, low_us, high_us):
    """
    Binary search between low (no move) and high (moves) to find threshold.
    Assumes: at low_us -> NO movement, at high_us -> movement.
    """
    while high_us - low_us > 2:
        mid = (low_us + high_us) // 2
        set_us(pca, ch, mid)
        time.sleep(SETTLE_S)
        if confirm_move(mid):
            high_us = mid
        else:
            low_us = mid
    return high_us

def find_forward(pca, ch):
    print("\n=== Forward threshold search ===")
    no_move = NEUTRAL_US
    set_us(pca, ch, no_move)
    time.sleep(SETTLE_S)

    # Coarse sweep upward until it starts to move
    pulse = max(FWD_START_US, NEUTRAL_US + 5)
    while pulse <= FWD_MAX_US:
        set_us(pca, ch, pulse)
        time.sleep(SETTLE_S)
        if confirm_move(pulse):
            # refine between 'no_move' and 'pulse'
            thr = refine_threshold(pca, ch, no_move, pulse)
            print(f"? Forward engages at ~{thr} us")
            return thr
        else:
            no_move = pulse
            pulse += COARSE_STEP_US

    print("? Could not detect forward movement within range.")
    return None
def find_reverse(pca, ch):
    print("\n=== Reverse threshold search ===")
    no_move = NEUTRAL_US
    set_us(pca, ch, no_move)
    time.sleep(SETTLE_S)

    # Coarse sweep downward until it starts to move
    pulse = min(REV_START_US, NEUTRAL_US - 5)
    while pulse >= REV_MIN_US:
        set_us(pca, ch, pulse)
        time.sleep(SETTLE_S)
        if confirm_move(pulse):
            # refine between 'pulse' and 'no_move' (now pulse moves)
            thr = refine_threshold(pca, ch, pulse, no_move)
            print(f"? Reverse engages at ~{thr} us")
            return thr
        else:
            no_move = pulse
            pulse -= COARSE_STEP_US

    print("? Could not detect reverse movement within range.")
    return None

def main():
    print("=== ESC Deadband Finder (PCA9685) ===")
    print("Safety: Wheels OFF the ground. Press 'q' anytime to quit.\n")

    i2c = busio.I2C(board.SCL, board.SDA)
    pca = PCA9685(i2c)
    pca.frequency = PWM_FREQ

    try:
        # Arm at neutral
        print(f"Arming at neutral {NEUTRAL_US} us for {ARM_S}s ...")
        set_us(pca, ESC_CH, NEUTRAL_US)
        time.sleep(ARM_S)

        rev_thr = find_reverse(pca, ESC_CH)
        # Return to neutral between tests
        set_us(pca, ESC_CH, NEUTRAL_US)
        time.sleep(0.5)
        fwd_thr = find_forward(pca, ESC_CH)

        print("\n=== Results ===")
        print(f"Neutral: {NEUTRAL_US} us")
        if rev_thr: print(f"Reverse engages at: {rev_thr} us")
        if fwd_thr: print(f"Forward engages at: {fwd_thr} us")

        if rev_thr and fwd_thr:
            print(f"Suggested deadband: {rev_thr} .. {fwd_thr} us")
            print("Use these as DEADBAND_LOW_US and DEADBAND_HIGH_US in your control code.")
        print("\nDone. Returning to neutral.")
        set_us(pca, ESC_CH, NEUTRAL_US)
        time.sleep(0.5)

    finally:
        try:
            set_us(pca, ESC_CH, NEUTRAL_US)
            time.sleep(0.2)
            pca.deinit()
        except Exception:
            pass

if __name__ == "__main__":
    main()