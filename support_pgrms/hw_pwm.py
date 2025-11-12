#!/usr/bin/env python3
import time
import os

# Use pwmchip0 and PWM1 (GPIO19). For GPIO18, change to "pwm0".
PWM_CHIP = "/sys/class/pwm/pwmchip0"
PWM = f"{PWM_CHIP}/pwm1"

PERIOD_NS = 20_000_000  # 20 ms = 50 Hz

def write(path, value):
    with open(path, "w") as f:
        f.write(str(value))

# Export channel if not already
if not os.path.isdir(PWM):
    write(f"{PWM_CHIP}/export", 1)  # 1 = pwm1 (GPIO19)

# Set period and enable
write(f"{PWM}/period", PERIOD_NS)
write(f"{PWM}/enable", 1)

def set_pulse_us(us):
    duty = us * 1000  # microseconds to nanoseconds
    write(f"{PWM}/duty_cycle", duty)

print("Sending pulses on GPIO19 (pin 35)... Ctrl+C to stop.")
try:
    while True:
        # Neutral
        set_pulse_us(1500)
        print("1500 us (neutral)")
        time.sleep(2)

        # Forward
        set_pulse_us(1800)
        print("1800 us (forward/right)")
        time.sleep(2)

        # Reverse/left
        set_pulse_us(1200)
        print("1200 us (reverse/left)")
        time.sleep(2)
except KeyboardInterrupt:
    print("Stopping...")
    set_pulse_us(1500)  # safe neutral
    time.sleep(0.5)
    write(f"{PWM}/enable", 0)
