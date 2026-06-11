def extract_features(speed, rpm, throttle, prev_speed, prev_throttle, interval):
    """
    Compute features from raw OBD values.
    acceleration  : km/h per second (speed delta over poll interval)
    delta_throttle: throttle % change per poll
    """
    acceleration   = (speed - prev_speed) / max(interval, 0.01)
    delta_throttle = throttle - prev_throttle
    return [speed, rpm, throttle, acceleration, delta_throttle]


def rule_based_label(features):
    """
    Generates bootstrap training labels from raw OBD features.

    Key fix: RPM < 1000 no longer auto-labels as Smooth.
    Idle RPM should be labelled by the full feature context,
    otherwise the model trains mostly on Smooth and predicts
    nothing else.

    Label boundaries (km/h/s² for acceleration):
      Smooth     : gentle inputs, low RPM, low throttle
      Normal     : moderate everyday driving
      Aggressive : high RPM or heavy throttle
      Rash       : sudden large acceleration or throttle spike
    """
    speed, rpm, throttle, acc, d_throttle = features

    # ── Rash ──────────────────────────────────────────────────────────────────
    # Large sudden acceleration OR violent throttle stab
    if abs(acc) > 15:            # >15 km/h/s change — very sudden
        return "Rash"
    if d_throttle > 25:          # throttle slammed down by 25%+ in one tick
        return "Rash"
    if rpm > 4500:               # red-line revving
        return "Rash"

    # ── Aggressive ────────────────────────────────────────────────────────────
    if abs(acc) > 7:             # strong acceleration or braking
        return "Aggressive"
    if d_throttle > 12:          # quick throttle movement
        return "Aggressive"
    if rpm > 3000 and throttle > 55:   # high revs AND heavy throttle together
        return "Aggressive"
    if throttle > 80:            # very heavy throttle regardless of RPM
        return "Aggressive"

    # ── Smooth ────────────────────────────────────────────────────────────────
    # Only label Smooth when inputs are genuinely gentle
    if (abs(acc) < 3
            and abs(d_throttle) < 5
            and throttle < 35
            and rpm < 2200):
        return "Smooth"

    # ── Normal ────────────────────────────────────────────────────────────────
    return "Normal"