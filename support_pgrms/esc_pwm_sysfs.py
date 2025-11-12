#!/usr/bin/env python3
import time, os, sys, glob

# ====== CONFIG ======
PWM_PIN = 1               # 1 -> GPIO19 (PWM1), 0 -> GPIO18 (PWM0)
PERIOD_NS = 20_000_000    # 20 ms => 50 Hz
US_MIN = 1000             # 1000?2000 us typical for ESC
US_MAX = 2000
US_SAFE_MAX = 1850        # safety cap; raise only if needed
# ====================

def find_pwmchip():
    chips = sorted(glob.glob("/sys/class/pwm/pwmchip*"))
    if not chips:
        print("No pwmchip found. Did you add dtoverlay=pwm-2chan and reboot?")
        sys.exit(1)
    # Prefer a chip reporting npwm >= 2
    for ch in chips:
        try:
            with open(os.path.join(ch, "npwm")) as f:
                if int(f.read().strip()) >= 2:
                    return ch
        except:
            pass
    return chips[0]

def write(path, value):
    with open(path, "w") as f:
        f.write(str(value))

def us_to_ns(us): return us * 1000

def pct_to_us(pct):
    pct = max(0.0, min(100.0, float(pct)))
    us = US_MIN + (US_MAX - US_MIN) * (pct / 100.0)
    return min(us, US_SAFE_MAX)

def arm(pwm_dir):
    print("Arming at MIN throttle?")
    write(os.path.join(pwm_dir, "duty_cycle"), us_to_ns(US_MIN))
    time.sleep(2.0)
    print("Armed (after ESC beeps).")

def calibrate(pwm_dir):
    print("\n=== ESC CALIBRATION ===")
    input("1) DISCONNECT ESC POWER (battery). Press Enter when disconnected? ")
    print("2) Sending MAX throttle. NOW CONNECT ESC POWER.")
    write(os.path.join(pwm_dir, "duty_cycle"), us_to_ns(US_MAX))
    input("   After MAX beeps finish, press Enter to set MIN? ")
    write(os.path.join(pwm_dir, "duty_cycle"), us_to_ns(US_MIN))
    print("3) Waiting a few seconds for MIN beeps?")
    time.sleep(3.0)
    arm(pwm_dir)

def main():
    chip = find_pwmchip()
    pwm_dir = os.path.join(chip, f"pwm{PWM_PIN}")
    # export if needed
    if not os.path.isdir(pwm_dir):
        write(os.path.join(chip, "export"), PWM_PIN)
    # ensure period first, then duty, then enable
    write(os.path.join(pwm_dir, "period"), PERIOD_NS)
    write(os.path.join(pwm_dir, "duty_cycle"), us_to_ns(US_MIN))
    write(os.path.join(pwm_dir, "enable"), 1)

    print(f"Using {pwm_dir} at 50 Hz.")
    print("Commands: arm | calibrate | set <0-100> | ramp <start> <end> <sec> | stop | quit")

    while True:
        try:
            parts = input("> ").strip().split()
        except (EOFError, KeyboardInterrupt):
            parts = ["quit"]
        if not parts: continue
        cmd = parts[0].lower()

        if cmd == "quit":
            break
        elif cmd == "arm":
            arm(pwm_dir)
        elif cmd == "calibrate":
            calibrate(pwm_dir)
        elif cmd == "set" and len(parts) == 2:
            pct = float(parts[1])
            us = pct_to_us(pct)
            write(os.path.join(pwm_dir, "duty_cycle"), us_to_ns(int(us)))
            print(f"Throttle {pct:.1f}% -> {int(us)} us")
        elif cmd == "ramp" and len(parts) == 4:
            s, e, dur = float(parts[1]), float(parts[2]), float(parts[3])
            steps = max(1, int(dur * 20))  # ~20 steps/s
            for i in range(steps + 1):
                t = i / steps
                pct = s + (e - s) * t
                us = pct_to_us(pct)
                write(os.path.join(pwm_dir, "duty_cycle"), us_to_ns(int(us)))
                time.sleep(1/20)
            print("Ramp done.")
        elif cmd == "stop":
            write(os.path.join(pwm_dir, "duty_cycle"), us_to_ns(US_MIN))
            print("Throttle set to MIN.")
        else:
            print("Unknown command.")

    # safe-off
    try:
        write(os.path.join(pwm_dir, "duty_cycle"), us_to_ns(US_MIN))
        time.sleep(0.2)
        write(os.path.join(pwm_dir, "enable"), 0)
    except:
        pass
    print("Exited safely.")

if __name__ == "__main__":
    if os.geteuid() != 0:
        print("Run with sudo (writes to /sys/class/pwm).")
        sys.exit(1)
    main()
