import obd
import os
import json
import time

LOG_FILE = "data/dtc_history.json"

# Basic severity classification by prefix
SEVERITY_MAP = {
    "P0": "HIGH",
    "P1": "MEDIUM",
    "P2": "HIGH",
    "P3": "MEDIUM",
    "C": "MEDIUM",
    "B": "LOW",
    "U": "LOW"
}

# Basic repair suggestions (extendable)
REPAIR_MAP = {
    "P0300": "Check spark plugs, ignition coils, fuel injectors.",
    "P0171": "Check for vacuum leaks or faulty MAF sensor.",
    "P0420": "Catalytic converter efficiency low. Inspect exhaust system.",
    "P0113": "Check intake air temperature sensor."
}

previous_dtc_codes = set()


def classify_severity(code):
    prefix = code[:2]
    return SEVERITY_MAP.get(prefix, "UNKNOWN")


def get_repair_recommendation(code):
    return REPAIR_MAP.get(code, "Consult service manual or mechanic.")


def log_dtc_history(dtcs):
    os.makedirs("data", exist_ok=True)

    entry = {
        "timestamp": time.time(),
        "dtcs": dtcs
    }

    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r") as f:
            history = json.load(f)
    else:
        history = []

    history.append(entry)

    with open(LOG_FILE, "w") as f:
        json.dump(history, f, indent=2)


def get_dtc_history():
    if not os.path.exists(LOG_FILE):
        return []

    with open(LOG_FILE, "r") as f:
        return json.load(f)


def process_dtcs(connection):
    global previous_dtc_codes

    response = connection.query(obd.commands.GET_DTC)

    if response.is_null():
        return {
            "dtcs": [],
            "mil": False,
            "new_detected": False
        }

    raw_dtcs = response.value
    current_codes = set(code for code, _ in raw_dtcs)

    new_detected = not current_codes.issubset(previous_dtc_codes)

    dtc_list = []

    for code, desc in raw_dtcs:
        dtc_list.append({
            "code": code,
            "description": desc,
            "severity": classify_severity(code),
            "recommendation": get_repair_recommendation(code)
        })

    if new_detected and len(dtc_list) > 0:
        log_dtc_history(dtc_list)

    previous_dtc_codes = current_codes

    return {
        "dtcs": dtc_list,
        "mil": len(dtc_list) > 0,
        "new_detected": new_detected
    }