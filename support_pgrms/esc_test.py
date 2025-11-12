
import RPi.GPIO as GPIO
import time

PIN = 13      # ESC signal pin
FREQ = 50     # 50 Hz (20ms)

def us_to_duty(us):
    return (us / 20000.0) * 100.0

GPIO.setmode(GPIO.BCM)
GPIO.setup(PIN, GPIO.OUT)
pwm = GPIO.PWM(PIN, FREQ)
pwm.start(0)

def set_us(us):
    duty = us_to_duty(us)
    print(f"Sending {us} us ({duty:.2f}% duty)")
    pwm.ChangeDutyCycle(duty)

try:
    # Neutral
    set_us(1500)
    time.sleep(10)

    # Forward slow (should start around 1650)
    set_us(1575)
    time.sleep(3)
    set_us(1650)
    time.sleep(3)
    
     # Forward faster
    set_us(1750)
    time.sleep(3)

    # Forward faster
    set_us(1800)
    time.sleep(3)

    # Back to neutral
    set_us(1500)
    time.sleep(3)

    # Reverse (engages ~1450)
    set_us(1400)
    time.sleep(3)

    # Neutral safe
    set_us(1500)
    time.sleep(2)

finally:
    pwm.ChangeDutyCycle(0)
    pwm.stop()
    GPIO.cleanup()
