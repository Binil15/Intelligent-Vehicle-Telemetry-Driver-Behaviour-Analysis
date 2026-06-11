import time
from collections import deque
from src.analytics.performance_metrics import compute_metrics

_prev_acc        = 0.0
_stationary_ctr  = 0
_prev_speed      = 0.0
_prev_time       = time.time()
_prev_gps_speed  = None
_prev_gps_time   = None

# 🔥 SHORTER WINDOW → more responsive acceleration
_speed_window    = deque(maxlen=6)

def _window_accel(window):
    if len(window) < 3:
        return 0.0

    dt_total = (len(window) - 1) * 0.3
    dv_kmh   = window[-1] - window[0]

    return (dv_kmh / 3.6) / dt_total  # m/s²


def compute_fusion(obd: dict, gps: dict, imu: dict) -> dict:
    global _prev_acc, _stationary_ctr
    global _prev_speed, _prev_time
    global _prev_gps_speed, _prev_gps_time

    now = time.time()
    dt  = max(now - _prev_time, 0.05)
    _prev_time = now

    # ── RAW INPUTS ─────────────────────────────
    speed_obd  = float(obd.get("speed", 0) or 0)
    speed_gps  = float(gps.get("gps_speed", 0) or 0)
    gps_valid  = bool(gps.get("gps_valid", False))
    throttle   = float(obd.get("throttle_pos", 0) or 0)

    linear_acc = float(imu.get("linear_acc_x", 0) or 0)
    acc_y      = float(imu.get("acc_y", 0) or 0)

    if speed_gps < 2.5:
        speed_gps = 0.0

    # ── FUSED SPEED ───────────────────────────
    if speed_obd > 0:
        fused_speed = speed_obd
    elif gps_valid and speed_gps > 0:
        fused_speed = speed_gps
    else:
        fused_speed = 0.0

    _speed_window.append(fused_speed)
    _prev_speed = fused_speed

    # 🔥 RESPONSIVE acceleration
    trend_accel_ms2 = _window_accel(_speed_window)

    # 🔥 STRONGER IMU RESPONSE (less lag)
    smoothed_imu = 0.7 * linear_acc + 0.3 * _prev_acc
    _prev_acc    = smoothed_imu

    # ── METRICS (UNCHANGED — braking stays same)
    metrics = compute_metrics(smoothed_imu, acc_y)

    # ── GPS BRAKING BLEND (UNCHANGED)
    gps_decel = 0.0
    if gps_valid:
        if _prev_gps_speed is not None and _prev_gps_time is not None:
            gps_dt = now - _prev_gps_time
            if gps_dt > 0.05:
                gps_decel = (_prev_gps_speed - speed_gps) / (gps_dt * 3.6)
                gps_decel = max(gps_decel, 0.0)
        _prev_gps_speed = speed_gps
        _prev_gps_time  = now

    imu_braking = metrics["braking_intensity"]

    if gps_valid and gps_decel > 2.0 and throttle < 5:
        gps_braking     = min((gps_decel / 8.0) * 100, 100)
        blended_braking = max(imu_braking, gps_braking * 0.7)
    else:
        blended_braking = imu_braking

    blended_braking = round(min(blended_braking, 100), 1)
    metrics["braking_intensity"] = blended_braking

    if   blended_braking == 0:  metrics["brake_severity"] = "NONE"
    elif blended_braking < 25:  metrics["brake_severity"] = "LIGHT"
    elif blended_braking < 55:  metrics["brake_severity"] = "MEDIUM"
    elif blended_braking < 80:  metrics["brake_severity"] = "HARD"
    else:                       metrics["brake_severity"] = "EMERGENCY"

    # ── MOTION STATE (slightly tuned, not aggressive)
    imu_decel = abs(smoothed_imu)

    if fused_speed < 2.0 and imu_decel < 0.08:
        _stationary_ctr += 1
    else:
        _stationary_ctr = 0

    if metrics["braking_intensity"] > 15:
        motion_state = "BRAKING"

    elif _stationary_ctr >= 5:
        motion_state = "STATIONARY"

    elif fused_speed > 2 and throttle > 10 and trend_accel_ms2 > 0.15:
        motion_state = "ACCELERATING"

    elif fused_speed > 5 and throttle < 8 and trend_accel_ms2 < -0.15:
        motion_state = "COASTING"

    else:
        motion_state = "CRUISING"

    # ── CONFIDENCE
    confidence = 0.4
    if speed_obd > 0:            confidence += 0.25
    if gps_valid:                confidence += 0.20
    if abs(smoothed_imu) > 0.05: confidence += 0.10
    if throttle > 0:             confidence += 0.05

    confidence = round(min(confidence, 1.0), 2)

    return {
        "fused_speed":       round(fused_speed, 2),
        "linear_acc":        round(smoothed_imu, 3),
        "speed_accel_ms2":   round(trend_accel_ms2, 3),
        "gps_decel":         round(gps_decel, 3),
        "motion_state":      motion_state,
        "fusion_confidence": confidence,
        **metrics,
    }