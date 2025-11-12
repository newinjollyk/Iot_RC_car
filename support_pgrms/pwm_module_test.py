import board, busio, time
from adafruit_pca9685 import PCA9685

i2c = busio.I2C(board.SCL, board.SDA)
pca = PCA9685(i2c)
pca.frequency = 50

def us_to_duty(us):
    return int((us / 20000) * 0xFFFF)

CH_ESC = 4

print("Neutral 1500 ")
pca.channels[CH_ESC].duty_cycle = us_to_duty(1500)
time.sleep(10)

print("Forward 1650 ")
pca.channels[CH_ESC].duty_cycle = us_to_duty(1650)
time.sleep(2)

print("Reverse 1400 ")
pca.channels[CH_ESC].duty_cycle = us_to_duty(1400)
time.sleep(2)

print("Back to neutral")
pca.channels[CH_ESC].duty_cycle = us_to_duty(1500)
time.sleep(1)

pca.deinit()
