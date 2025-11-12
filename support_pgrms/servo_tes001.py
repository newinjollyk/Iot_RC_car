import RPi.GPIO as GPIO
import time

PIN = 12           # steering servo pin
FREQ = 50          # 50 Hz (20 ms period)

# === Tweak these to your servo ===
LEFT_US   = 600   # left limit in microseconds                    CENTER_US = 900
CENTER_US = 900

# center
RIGHT_US  = 1200   # right limit

def us_to_duty(us, period_ms=20.0):
    # duty cycle (%) = pulse_width / period * 100
    return (us / (period_ms * 1000.0)) * 100.0

def set_us(pwm, us):
    duty = us_to_duty(us)
    print(duty)
    pwm.ChangeDutyCycle(duty)

GPIO.setmode(GPIO.BCM)
GPIO.setup(PIN, GPIO.OUT)

pwm = GPIO.PWM(PIN, FREQ)
pwm.start(0)

try:
    # Center
    print(f"Center ~{CENTER_US} us")
    set_us(pwm, CENTER_US); time.sleep(3)
    # Righ
    print(f"Right  ~{RIGHT_US} us")
    set_us(pwm, RIGHT_US); time.sleep(3)

    # Left
    print(f"Left   ~{LEFT_US} us")
    set_us(pwm, LEFT_US); time.sleep(3)

    # Back to Center (safe)
    print("Back to center")
    set_us(pwm, CENTER_US); time.sleep(2)
    

finally:
    pwm.ChangeDutyCycle(0)  # stop pulses
    pwm.stop()
    GPIO.cleanup()