import joblib
import os
import pandas as pd
from collections import deque
rash_counter = 0
MODEL_PATH = "models/driving_model.pkl"

_model = None

# Faster response
history = deque(maxlen=3)


def load_model():
    global _model
    if _model is None:
        if not os.path.exists(MODEL_PATH):
            raise FileNotFoundError("Model not found. Train first.")
        _model = joblib.load(MODEL_PATH)
        print("[AI] RandomForest model loaded")
    return _model


def predict_behavior(data):
    global rash_counter
    model = load_model()

    # -----------------------------
    # FEATURES
    # -----------------------------
    speed = data.get("speed", 0)
    rpm = data.get("rpm", 0)
    throttle = data.get("throttle_pos", 0)

    acceleration = data.get("speed_accel_ms2", 0) * 3.6
    delta_throttle = data.get("delta_throttle", 0)
    braking_intensity = data.get("braking_intensity", 0)
    cornering_force = data.get("cornering_force", 0)

    # -----------------------------
    # 🚨 RULE ENGINE (FINAL FIX)
    # -----------------------------

    if (
        braking_intensity > 50 and
        cornering_force > 0.4
    ):
        print("[RULE] Rash (brake + turn)")
        rash_counter = 3
        return "Rash", 0.95

    if braking_intensity > 55:
        print("[RULE] Rash (hard braking)")
        rash_counter = 3
        return "Rash", 0.95
    
    if rpm > 4000:
        print("[RULE] Rash (high RPM)")
        return "Rash", 0.95
    
    if cornering_force > 0.3:
        print("[RULE] Aggressive (hard turn)")
        return "Aggressive", 0.95
    
    if speed > 80 :
        print("[RULE] Aggressive (high speed)")
        return "Aggressive", 0.95
    
    if speed > 100:
        print("[RULE] Rash (very high speed)")
        rash_counter = 3
        return "Rash", 0.95
    
    if throttle > 70 and acceleration > 3:
        print("[RULE] Aggressive (throttle + accel)")
        return "Aggressive", 0.95

    if throttle > 60:
        print("[RULE] Normal (throttle)")
        return "Normal", 0.95

    if acceleration > 4:
        print("[RULE] Normal (acceleration)")
        return "Normal", 0.95

    if delta_throttle > 30:
        print("[RULE] Normal (throttle spike)")
        return "Normal", 0.95

    if (
        abs(acceleration) < 0.5 and
        abs(delta_throttle) < 1.5 and
        braking_intensity < 2 and
        throttle < 15 and
        speed > 5 
    ):
        print("[RULE] Smooth detected")
        return "Smooth", 0.9
    
    if rash_counter > 0:
        rash_counter -= 1
        print("[RASH HOLD]")
        return "Rash", 0.9

    # -----------------------------
    # 🤖 ML PREDICTION
    # -----------------------------
    features = {
        "speed": speed,
        "rpm": rpm,
        "throttle_pos": throttle,
        "acceleration": acceleration,
        "delta_throttle": delta_throttle,
        "braking_intensity": braking_intensity,
        "cornering_force": cornering_force
    }

    print("FEATURES:", features)

    df = pd.DataFrame([features])

    prediction = model.predict(df)[0]
    probabilities = model.predict_proba(df)[0]
    class_labels = model.classes_

    debug_probs = {
        cls: round(float(prob), 3)
        for cls, prob in zip(class_labels, probabilities)
    }

    print("[AI DEBUG]", debug_probs)

    confidence = max(probabilities)

    if prediction == "Smooth":
        if (
            abs(acceleration) > 2 or
            braking_intensity > 5 or
            throttle > 30
        ):
            prediction = "Normal"

    if confidence < 0.6:
        prediction = "Normal"

    # -----------------------------
    # 🔄 SMOOTHING
    # -----------------------------
    history.append(prediction)

    final_prediction = max(set(history), key=history.count)
    consistency = history.count(final_prediction) / len(history)

    final_confidence = round(float(confidence * consistency), 2)

    print(f"[AI FINAL] {final_prediction} (consistency={consistency:.2f})")

    return final_prediction, final_confidence