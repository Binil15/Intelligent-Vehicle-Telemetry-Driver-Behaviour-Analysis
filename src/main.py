import os
from flask import Flask, render_template
from src.api.routes import api
from src.obd.obd_reader import start_obd_reader
from src.obd.obd_connection import connect_async
from src.sensors.gps_reader import start_gps_reader
from src.sensors.imu_reader import start_imu_reader

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static")
)

app.register_blueprint(api, url_prefix="/api")


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/dtc")
def dtc_page():
    return render_template("dtc.html")


@app.route("/trips")
def trips_page():
    return render_template("trips.html")


if __name__ == "__main__":
    from src.trips.trip_recorder import retry_pending

    # ❌ REMOVED: start_online_training()

    connect_async()          # non-blocking — app starts immediately
    start_obd_reader()
    start_gps_reader()
    start_imu_reader()
    retry_pending()          # re-analyze any trips that failed last session

    app.run(host="0.0.0.0", port=5000, debug=False)