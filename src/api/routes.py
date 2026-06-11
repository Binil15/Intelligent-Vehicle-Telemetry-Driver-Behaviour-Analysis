from flask import Blueprint, Response, jsonify, send_file, request
from src.obd.obd_connection import (
    get_connection, get_status as obd_status,
    connect_async, disconnect
)
from src.obd.obd_reader import get_latest_telemetry
from src.dtc.dtc_manager import process_dtcs, get_dtc_history
from src.trips.trip_recorder import (
    manual_start, manual_stop, get_status,
    list_trips, get_trip
)
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
import json
import time
import obd
import os

api = Blueprint("api", __name__)


# ── OBD connection control ────────────────────────────────────────────────────

@api.route("/obd/status")
def obd_status_route():
    return jsonify(obd_status())


@api.route("/obd/connect", methods=["POST"])
def obd_connect():
    connect_async()
    return jsonify({"status": "connecting"})


@api.route("/obd/disconnect", methods=["POST"])
def obd_disconnect():
    disconnect()
    return jsonify({"status": "disconnected"})


# ── Telemetry stream ──────────────────────────────────────────────────────────

@api.route("/stream")
def stream():
    def event_stream():
        while True:
            data = get_latest_telemetry()
            yield f"data: {json.dumps(data)}\n\n"
            time.sleep(0.3)
    return Response(event_stream(), mimetype="text/event-stream")


@api.route("/debug/imu")
def debug_imu():
    """Live IMU + fusion debug — visit this while driving to tune thresholds."""
    data = get_latest_telemetry()
    keys = [
        "linear_acc", "acc_x", "acc_y", "acc_z",
        "motion_state", "braking_intensity", "brake_severity",
        "speed_accel_ms2", "fused_speed", "fusion_confidence",
    ]
    return jsonify({k: data.get(k, "N/A") for k in keys})



# ── DTC ───────────────────────────────────────────────────────────────────────

@api.route("/dtc")
def get_dtc():
    conn = get_connection()
    if not conn:
        return jsonify({"dtcs": [], "mil": False, "new_detected": False, "error": "OBD not connected"})
    return jsonify(process_dtcs(conn))


@api.route("/dtc/history")
def dtc_history():
    return jsonify(get_dtc_history())


@api.route("/dtc/clear")
def clear_dtc():
    conn = get_connection()
    if not conn:
        return jsonify({"error": "OBD not connected"}), 400
    conn.query(obd.commands.CLEAR_DTC)
    return jsonify({"status": "cleared"})


@api.route("/dtc/export")
def export_dtc_pdf():
    conn = get_connection()
    dtc_data = process_dtcs(conn)["dtcs"] if conn else []
    os.makedirs("data", exist_ok=True)
    file_path = "data/dtc_report.pdf"
    doc = SimpleDocTemplate(file_path, pagesize=A4)
    elements = []
    styles = getSampleStyleSheet()
    elements.append(Paragraph("<b>Vehicle DTC Report</b>", styles["Heading1"]))
    elements.append(Spacer(1, 12))
    if not dtc_data:
        elements.append(Paragraph("No active DTC codes.", styles["Normal"]))
    else:
        for dtc in dtc_data:
            text = (
                f"<b>Code:</b> {dtc['code']}<br/>"
                f"<b>Description:</b> {dtc['description']}<br/>"
                f"<b>Severity:</b> {dtc['severity']}<br/>"
                f"<b>Recommended Action:</b> {dtc['recommendation']}<br/><br/>"
            )
            elements.append(Paragraph(text, styles["Normal"]))
    doc.build(elements)
    return send_file(file_path, as_attachment=True)


# ── Trip control ──────────────────────────────────────────────────────────────

@api.route("/trip/start", methods=["POST"])
def trip_start():
    manual_start()
    return jsonify({"status": "started"})


@api.route("/trip/stop", methods=["POST"])
def trip_stop():
    manual_stop()
    return jsonify({"status": "stopped"})


@api.route("/trip/status")
def trip_status():
    return jsonify(get_status())


# ── Trip history ──────────────────────────────────────────────────────────────

@api.route("/trips")
def trips_list():
    return jsonify(list_trips())


@api.route("/trips/<int:trip_id>")
def trip_detail(trip_id):
    trip = get_trip(trip_id)
    if trip is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify(trip)


@api.route("/trips/<int:trip_id>/reanalyze", methods=["POST"])
def trip_reanalyze(trip_id):
    """Force re-run analysis on a trip — useful when analysis failed silently."""
    from src.trips.trip_recorder import _analyze_trip
    import os, threading
    filepath = f"data/trips/trip_{trip_id}.json"
    if not os.path.exists(filepath):
        return jsonify({"error": "Trip not found"}), 404
    # Reset analyzed flag so UI shows "Analyzing" during reprocess
    import json
    with open(filepath) as f:
        trip = json.load(f)
    trip["analyzed"] = False
    trip["report"]   = None
    with open(filepath, "w") as f:
        json.dump(trip, f)
    threading.Thread(target=_analyze_trip, args=(filepath,), daemon=False).start()
    return jsonify({"status": "reanalyzing", "trip_id": trip_id})


@api.route("/trips/<int:trip_id>/debug")
def trip_debug(trip_id):
    """Return raw trip metadata without the large samples array."""
    import json, os
    filepath = f"data/trips/trip_{trip_id}.json"
    if not os.path.exists(filepath):
        return jsonify({"error": "Not found"}), 404
    with open(filepath) as f:
        trip = json.load(f)
    # Return everything except samples to avoid huge response
    debug = {k: v for k, v in trip.items() if k != "samples"}
    debug["sample_count"] = len(trip.get("samples", []))
    debug["file_size_kb"] = round(os.path.getsize(filepath) / 1024, 1)
    return jsonify(debug)


@api.route("/trips/<int:trip_id>/export")
def trip_export_pdf(trip_id):
    trip = get_trip(trip_id)
    if trip is None:
        return jsonify({"error": "Not found"}), 404

    report = trip.get("report") or {}
    stats  = trip.get("stats")  or {}

    os.makedirs("data", exist_ok=True)
    file_path = f"data/trip_{trip_id}_report.pdf"
    doc = SimpleDocTemplate(file_path, pagesize=A4)
    elements = []
    styles = getSampleStyleSheet()

    from datetime import datetime
    date_str = datetime.fromtimestamp(trip["start_ts"]).strftime("%d %b %Y %H:%M")

    elements.append(Paragraph(f"<b>Trip Report — {date_str}</b>", styles["Heading1"]))
    elements.append(Spacer(1, 8))
    elements.append(Paragraph(
        f"Duration: {stats.get('duration_min','?')} min  |  "
        f"Score: {report.get('score','?')}/100  |  "
        f"Verdict: {report.get('verdict','?')}",
        styles["Normal"]
    ))
    elements.append(Spacer(1, 12))
    if report.get("narrative"):
        elements.append(Paragraph("<b>AI Analysis</b>", styles["Heading2"]))
        elements.append(Paragraph(report["narrative"], styles["Normal"]))
        elements.append(Spacer(1, 12))
    if report.get("breakdown"):
        elements.append(Paragraph("<b>Metric Breakdown</b>", styles["Heading2"]))
        for key, val in report["breakdown"].items():
            elements.append(Paragraph(
                f"<b>{key.replace('_',' ').title()}:</b> {val.get('rating','')} — {val.get('comment','')}",
                styles["Normal"]
            ))
        elements.append(Spacer(1, 12))
    if report.get("recommendations"):
        elements.append(Paragraph("<b>Recommendations</b>", styles["Heading2"]))
        for rec in report["recommendations"]:
            elements.append(Paragraph(f"• {rec}", styles["Normal"]))
        elements.append(Spacer(1, 12))
    if report.get("dtc_summary"):
        elements.append(Paragraph("<b>DTC Codes</b>", styles["Heading2"]))
        elements.append(Paragraph(report["dtc_summary"], styles["Normal"]))

    doc.build(elements)
    return send_file(file_path, as_attachment=True)