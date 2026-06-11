import time
import math
from collections import deque
import numpy as np

acc_window = deque(maxlen=8)
previous_acc = 0
previous_time = time.time()


def compute_metrics(linear_acc_x, acc_y):
    global previous_acc, previous_time

    current_time = time.time()
    dt = max(current_time - previous_time, 0.05)
    previous_time = current_time

    jerk = (linear_acc_x - previous_acc) / dt
    previous_acc = linear_acc_x

    acc_window.append(linear_acc_x)

    jerk_variance = np.std(acc_window)
    cornering_force = abs(acc_y)

    # ── FIXED BRAKING LOGIC ─────────────────────
    BRAKE_DEADZONE = -0.10   # stronger deadzone
    MAX_DECEL = 0.6          # more realistic max

    if linear_acc_x > BRAKE_DEADZONE:
        braking_intensity = 0
    else:
        decel = -linear_acc_x - abs(BRAKE_DEADZONE)
        decel = min(decel, MAX_DECEL)
        braking_intensity = (decel / MAX_DECEL) * 100

    # ── SEVERITY
    if braking_intensity == 0:
        brake_severity = "NONE"
    elif braking_intensity < 25:
        brake_severity = "LIGHT"
    elif braking_intensity < 55:
        brake_severity = "MEDIUM"
    elif braking_intensity < 80:
        brake_severity = "HARD"
    else:
        brake_severity = "EMERGENCY"

    # Safety
    if math.isnan(jerk): jerk = 0
    if math.isnan(jerk_variance): jerk_variance = 0

    return {
        "braking_intensity": round(braking_intensity, 1),
        "brake_severity": brake_severity,
        "cornering_force": round(cornering_force, 3),
        "jerk_variance": round(jerk_variance, 3),
    }