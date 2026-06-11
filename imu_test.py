import smbus2
import time
import math

# MPU6050 Registers
MPU_ADDR = 0x68
PWR_MGMT_1 = 0x6B
ACCEL_XOUT_H = 0x3B
GYRO_XOUT_H = 0x43

bus = smbus2.SMBus(1)

# Wake up MPU6050
bus.write_byte_data(MPU_ADDR, PWR_MGMT_1, 0)

def read_word(addr):
    high = bus.read_byte_data(MPU_ADDR, addr)
    low = bus.read_byte_data(MPU_ADDR, addr + 1)
    value = (high << 8) + low
    if value >= 0x8000:
        value = -((65535 - value) + 1)
    return value

while True:
    # Read accelerometer
    accel_x = read_word(ACCEL_XOUT_H)
    accel_y = read_word(ACCEL_XOUT_H + 2)
    accel_z = read_word(ACCEL_XOUT_H + 4)

    # Read gyroscope
    gyro_x = read_word(GYRO_XOUT_H)
    gyro_y = read_word(GYRO_XOUT_H + 2)
    gyro_z = read_word(GYRO_XOUT_H + 4)

    # Convert to real units
    Ax = accel_x / 16384.0
    Ay = accel_y / 16384.0
    Az = accel_z / 16384.0

    Gx = gyro_x / 131.0
    Gy = gyro_y / 131.0
    Gz = gyro_z / 131.0

    print("Acceleration (g): X={:.2f} Y={:.2f} Z={:.2f}".format(Ax, Ay, Az))
    print("Gyro (°/s):       X={:.2f} Y={:.2f} Z={:.2f}".format(Gx, Gy, Gz))
    print("-" * 50)

    time.sleep(1)
