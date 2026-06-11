import smbus2
import threading
import time

MPU_ADDR = 0x68
PWR_MGMT_1 = 0x6B
ACCEL_XOUT_H = 0x3B
GYRO_XOUT_H = 0x43

bus = smbus2.SMBus(1)

baseline_acc_x = None
calibration_samples = []
CALIBRATION_COUNT = 40

latest_imu_data = {}
_imu_lock = threading.Lock()


def read_word(addr):
    high = bus.read_byte_data(MPU_ADDR, addr)
    low = bus.read_byte_data(MPU_ADDR, addr + 1)
    value = (high << 8) + low
    if value >= 0x8000:
        value = -((65535 - value) + 1)
    return value


def imu_loop():
    global baseline_acc_x, latest_imu_data

    bus.write_byte_data(MPU_ADDR, PWR_MGMT_1, 0)
    print("[IMU] IMU thread started")

    while True:
        try:
            accel_x = read_word(ACCEL_XOUT_H)
            accel_y = read_word(ACCEL_XOUT_H + 2)
            accel_z = read_word(ACCEL_XOUT_H + 4)

            ax = accel_x / 16384.0
            ay = accel_y / 16384.0
            az = accel_z / 16384.0

            # --- Calibration Phase ---
            if baseline_acc_x is None:
                calibration_samples.append(ax)

                if len(calibration_samples) >= CALIBRATION_COUNT:
                    baseline_acc_x = sum(calibration_samples) / len(calibration_samples)
                    print(f"[IMU] Baseline calibrated: {baseline_acc_x:.3f}")

                time.sleep(0.05)
                continue  # FIXED: do NOT return

            linear_acc_x = ax - baseline_acc_x

            imu_data = {
                "acc_x": round(ax, 3),
                "linear_acc_x": round(linear_acc_x, 3),
                "acc_y": round(ay, 3),
                "acc_z": round(az, 3),
                "imu_timestamp": time.time()
            }

            with _imu_lock:
                latest_imu_data.update(imu_data)

        except Exception as e:
            print("[IMU] Read error:", e)

        time.sleep(0.05)


def start_imu_reader():
    threading.Thread(target=imu_loop, daemon=True).start()


def get_latest_imu():
    with _imu_lock:
        return dict(latest_imu_data)