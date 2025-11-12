import lgpio
import time

chip = lgpio.gpiochip_open(0)       # Open GPIO chip 0
pin = 18                            # GPIO pin for servo
lgpio.gpio_claim_output(chip, pin)  # Set as output

# Send servo pulse (1.5ms = center position)
for _ in range(50):  # send for ~1 second
    lgpio.gpio_write(chip, pin, 1)
    
    time.sleep(0.0015)  # 1.5 ms high
    lgpio.gpio_write(chip, pin, 0)
    time.sleep(0.0185)  # rest of 20 ms