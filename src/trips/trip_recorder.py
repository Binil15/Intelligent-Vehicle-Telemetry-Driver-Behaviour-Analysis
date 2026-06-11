import time
import threading
import json
import os

ENGINE_ON_RPM      = 300
ENGINE_OFF_RPM     = 100
ENGINE_OFF_SECONDS = 5
MIN_TRIP_SECONDS   = 15
TRIPS_DIR          = "data/trips"

os.makedirs(TRIPS_DIR, exist_ok=True)

_lock             = threading.Lock()
_recording        = False
_trip_buffer      = []
_trip_start_time  = None
_engine_off_since = None


# ── Public API ────────────────────────────────────────────────────────────────

def manual_start():
    _start_trip(reason="manual")

def manual_stop():
    _end_trip(reason="manual")

def feed(telemetry: dict):
    global _recording, _engine_off_since

    rpm = float(telemetry.get("rpm", 0) or 0)

    if not _recording and rpm >= ENGINE_ON_RPM:
        _start_trip(reason="engine_on")
        return

    if not _recording:
        return

    snapshot = {k: v for k, v in telemetry.items() if k != "explanation"}
    snapshot["_ts"] = time.time()
    with _lock:
        _trip_buffer.append(snapshot)

    if rpm < ENGINE_OFF_RPM:
        if _engine_off_since is None:
            with _lock:
                _engine_off_since = time.time()
        elif time.time() - _engine_off_since >= ENGINE_OFF_SECONDS:
            _end_trip(reason="engine_off")
    else:
        with _lock:
            _engine_off_since = None


def get_status() -> dict:
    with _lock:
        return {
            "recording": _recording,
            "duration":  round(time.time() - _trip_start_time, 1)
                         if _recording and _trip_start_time else 0,
            "samples":   len(_trip_buffer),
        }


def retry_pending():
    """
    Called at startup — re-analyze any trips that were saved but never analyzed
    (e.g. app crashed mid-analysis).
    """
    pending = []
    for fname in os.listdir(TRIPS_DIR):
        if not fname.endswith(".json") or "_samples" in fname:
            continue
        fpath = os.path.join(TRIPS_DIR, fname)
        try:
            with open(fpath) as f:
                t = json.load(f)
            if not t.get("analyzed", False):
                pending.append(fpath)
        except Exception:
            pass

    if not pending:
        return

    print(f"[TRIP] {len(pending)} unanalyzed trip(s) queued for retry")

    def _retry_all(paths):
        for i, fpath in enumerate(paths):
            if i > 0:
                time.sleep(5)   # stagger calls — avoid hammering API at once
            fname = os.path.basename(fpath)
            print(f"[TRIP] Re-queuing ({i+1}/{len(paths)}): {fname}")
            _analyze_trip(fpath)

    threading.Thread(target=_retry_all, args=(pending,), daemon=False).start()


# ── Internal ──────────────────────────────────────────────────────────────────

def _start_trip(reason="engine_on"):
    global _recording, _trip_start_time, _trip_buffer, _engine_off_since
    with _lock:
        if _recording:
            return
        _recording        = True
        _trip_start_time  = time.time()
        _trip_buffer      = []
        _engine_off_since = None
    print(f"[TRIP] Trip started ({reason})")


def _end_trip(reason="engine_off"):
    global _recording, _trip_buffer, _trip_start_time, _engine_off_since
    with _lock:
        if not _recording:
            return
        buf   = list(_trip_buffer)
        start = _trip_start_time

    duration = time.time() - start

    with _lock:
        _recording        = False
        _trip_buffer      = []
        _trip_start_time  = None
        _engine_off_since = None

    if duration < MIN_TRIP_SECONDS or len(buf) < 5:
        print(f"[TRIP] Trip too short ({duration:.0f}s) — discarded")
        return

    print(f"[TRIP] Trip ended ({reason}) — {len(buf)} samples, {duration:.0f}s")
    _save_trip(buf, start, duration, reason)


def _save_trip(buf, start, duration, reason):
    trip_id  = int(start)
    filepath = os.path.join(TRIPS_DIR, f"trip_{trip_id}.json")

    # Save samples in a separate file to keep the main JSON lean
    samples_path = os.path.join(TRIPS_DIR, f"trip_{trip_id}_samples.json")
    with open(samples_path, "w") as f:
        json.dump(buf, f)

    payload = {
        "trip_id":      trip_id,
        "start_ts":     start,
        "end_ts":       start + duration,
        "duration":     round(duration, 1),
        "end_reason":   reason,
        "samples_file": samples_path,   # reference, not inline
        "analyzed":     False,
        "stats":        None,
        "report":       None,
    }
    with open(filepath, "w") as f:
        json.dump(payload, f, indent=2)

    print(f"[TRIP] Saved → {filepath}  ({len(buf)} samples in {samples_path})")
    # daemon=False so analysis survives Flask debug-mode reloader
    threading.Thread(target=_analyze_trip, args=(filepath,), daemon=False).start()


# ── Analysis ──────────────────────────────────────────────────────────────────

def _analyze_trip(filepath: str):
    """Load trip, compute stats, call Grok, save report. Robust to all errors."""
    print(f"[TRIP] Starting analysis: {filepath}")
    try:
        import statistics

        with open(filepath) as f:
            trip = json.load(f)

        # Load samples — may be inline (old format) or in separate file
        if "samples" in trip:
            samples = trip["samples"]
        elif "samples_file" in trip and os.path.exists(trip["samples_file"]):
            with open(trip["samples_file"]) as sf:
                samples = json.load(sf)
        else:
            samples = []

        duration = trip["duration"]
        print(f"[TRIP] Loaded {len(samples)} samples, duration={duration}s")

        if len(samples) < 3:
            raise ValueError(f"Too few samples: {len(samples)}")

        def col(key):
            vals = []
            for s in samples:
                v = s.get(key)
                if v is not None:
                    try:
                        vals.append(float(v))
                    except (TypeError, ValueError):
                        pass
            return vals

        speeds     = col("fused_speed") or col("speed")
        rpms       = col("rpm")
        throttles  = col("throttle_pos")
        braking    = col("braking_intensity")
        cornering  = col("cornering_force")
        jerk       = col("jerk_variance")
        linear_acc = col("linear_acc")
        gps_decel  = col("gps_decel")

        def safe(lst, fn, default=0):
            try:
                return round(fn(lst), 2) if lst else default
            except Exception:
                return default

        gps_hard_brakes      = sum(1 for d in gps_decel if d > 3.0)
        gps_emergency_brakes = sum(1 for d in gps_decel if d > 6.0)

        stats = {
            "duration_min":        round(duration / 60, 1),
            "max_speed":           safe(speeds,    max),
            "avg_speed":           safe(speeds,    statistics.mean),
            "max_rpm":             safe(rpms,      max),
            "avg_rpm":             safe(rpms,      statistics.mean),
            "avg_throttle":        safe(throttles, statistics.mean),
            "max_braking":         safe(braking,   max),
            "avg_braking":         safe(braking,   statistics.mean),
            "hard_braking_events": max(sum(1 for b in braking if b > 60), gps_hard_brakes),
            "emergency_braking":   max(sum(1 for b in braking if b > 85), gps_emergency_brakes),
            "max_cornering":       safe(cornering, max),
            "avg_cornering":       safe(cornering, statistics.mean),
            "avg_jerk":            safe(jerk,      statistics.mean),
            "max_jerk":            safe(jerk,      max),
            "harsh_accel_events":  sum(1 for a in linear_acc if a >  0.3),
            "harsh_brake_events":  sum(1 for a in linear_acc if a < -0.3),
            "gps_hard_brakes":     gps_hard_brakes,
            "gps_emergency_brakes":gps_emergency_brakes,
            "motion_states":       _count_states(samples),
            "dtc_codes":           _collect_dtcs(samples),
            "speed_dist": {
                "0_30":   sum(1 for s in speeds if s < 30),
                "30_60":  sum(1 for s in speeds if 30  <= s < 60),
                "60_90":  sum(1 for s in speeds if 60  <= s < 90),
                "90_120": sum(1 for s in speeds if 90  <= s < 120),
                "120_":   sum(1 for s in speeds if s >= 120),
            },
        }

        print(f"[TRIP] Stats computed: max_speed={stats['max_speed']}, "
              f"max_rpm={stats['max_rpm']}, hard_brakes={stats['hard_braking_events']}")

        report = _call_huggingface(stats)

        trip["analyzed"] = True
        trip["stats"]    = stats
        trip["report"]   = report
        # Don't embed samples inline — keep file small
        trip.pop("samples", None)

        with open(filepath, "w") as f:
            json.dump(trip, f, indent=2)

        print(f"[TRIP] ✓ Analysis complete — score={report.get('score')} "
              f"verdict={report.get('verdict')} → {filepath}")

    except Exception as e:
        import traceback
        print(f"[TRIP] ✗ Analysis FAILED: {e}")
        traceback.print_exc()
        # Always mark analyzed so UI doesn't spin forever
        try:
            with open(filepath) as f:
                trip = json.load(f)
            trip["analyzed"] = True
            trip["report"]   = _error_report(str(e))
            trip.pop("samples", None)
            with open(filepath, "w") as f:
                json.dump(trip, f, indent=2)
            print(f"[TRIP] Error report saved to {filepath}")
        except Exception as e2:
            print(f"[TRIP] Could not save error report: {e2}")


def _count_states(samples):
    counts = {}
    for s in samples:
        state = s.get("motion_state", "UNKNOWN")
        counts[state] = counts.get(state, 0) + 1
    return counts


def _collect_dtcs(samples):
    seen = set()
    for s in samples:
        dtc = s.get("dtc_codes")
        if dtc and isinstance(dtc, list):
            for code in dtc:
                seen.add(str(code))
    return list(seen)


def _error_report(reason: str) -> dict:
    return {
        "score":           0,
        "verdict":         "Error",
        "narrative":       f"Analysis failed: {reason}",
        "breakdown":       {},
        "highlights":      [],
        "concerns":        [f"Error: {reason}"],
        "recommendations": [
            "Check that GROQ_API_KEY is correct in .env or environment",
            "Check Pi has internet: ping api.groq.com",
            "Verify your Groq account has available credits or free tier limit",
            "Use /api/trips/<id>/reanalyze to retry",
        ],
        "dtc_summary": "Unknown — analysis failed",
    }


def _load_env_key(key: str) -> str:
    """
    Read an API key from .env file first, then fall back to environment variable.
    .env file should be in the project root (same folder as main.py / config.py).
    Format:  KEY=value  (one per line, # for comments)
    """
    # Try .env file
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".env")
    env_path = os.path.normpath(env_path)
    if os.path.exists(env_path):
        try:
            with open(env_path) as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("#") or "=" not in line:
                        continue
                    k, _, v = line.partition("=")
                    if k.strip() == key:
                        val = v.strip().strip('"').strip("'")
                        print(f"[ENV] Found {key} in .env (starts with {val[:6]}...)")
                        return val
        except Exception as e:
            print(f"[ENV] Could not read .env: {e}")

    # Fall back to OS environment variable
    val = os.environ.get(key, "").strip()
    if val:
        print(f"[ENV] Found {key} in system environment (starts with {val[:6]}...)")
    return val


def _call_huggingface(stats: dict) -> dict:
    import json
    from huggingface_hub import InferenceClient

    api_key = _load_env_key("HUGGINGFACE_API_KEY")

    if not api_key:
        return _error_report("HUGGINGFACE_API_KEY not set")

    # ✅ Stable working model (change if needed)
    model_id = "meta-llama/Meta-Llama-3-8B-Instruct"

    client = InferenceClient(
        model=model_id,
        token=api_key
    )

    prompt = f"""
You are an expert driving behaviour analyst.

Return ONLY valid JSON.

Trip stats:
- Duration: {stats['duration_min']} min
- Max speed: {stats['max_speed']}
- Avg speed: {stats['avg_speed']}
- Max RPM: {stats['max_rpm']}
- Avg RPM: {stats['avg_rpm']}
- Hard braking: {stats['hard_braking_events']}
- Emergency braking: {stats['emergency_braking']}
- Harsh acceleration: {stats['harsh_accel_events']}

Return JSON:
{{
  "score": 0-100,
  "verdict": "Excellent|Good|Average|Poor|Dangerous",
  "narrative": "short paragraph",
  "highlights": [],
  "concerns": [],
  "recommendations": []
}}
"""

    messages = [
        {
            "role": "system",
            "content": "Return only valid JSON. No extra text."
        },
        {
            "role": "user",
            "content": prompt
        }
    ]

    try:
        print("[TRIP] Calling HuggingFace via InferenceClient...")

        response = client.chat_completion(
            messages=messages,
            max_tokens=800,
            temperature=0.5,
        )

        text = response.choices[0].message.content.strip()

        print("[TRIP] Raw HF response:", text[:200])

        # Extract JSON safely
        start = text.find("{")
        end = text.rfind("}") + 1

        if start == -1 or end == -1:
            raise ValueError("No JSON found in response")

        json_text = text[start:end]

        parsed = json.loads(json_text)

        print(f"[TRIP] HF parsed OK — score={parsed.get('score')}")

        return parsed

    except Exception as e:
        print(f"[TRIP] HF error: {e}")
        return _error_report(str(e))

# ── Trip listing helpers ──────────────────────────────────────────────────────

def list_trips() -> list:
    trips = []
    for fname in sorted(os.listdir(TRIPS_DIR), reverse=True):
        if not fname.endswith(".json") or "_samples" in fname:
            continue
        try:
            with open(os.path.join(TRIPS_DIR, fname)) as f:
                t = json.load(f)
            trips.append({
                "trip_id":    t["trip_id"],
                "start_ts":   t["start_ts"],
                "duration":   t["duration"],
                "analyzed":   t.get("analyzed", False),
                "score":      t.get("report", {}).get("score")   if t.get("report") else None,
                "verdict":    t.get("report", {}).get("verdict") if t.get("report") else None,
                "end_reason": t.get("end_reason", "engine_off"),
            })
        except Exception as e:
            print(f"[TRIP] Error reading {fname}: {e}")
    return trips


def get_trip(trip_id: int):
    filepath = os.path.join(TRIPS_DIR, f"trip_{trip_id}.json")
    if not os.path.exists(filepath):
        return None
    with open(filepath) as f:
        return json.load(f)