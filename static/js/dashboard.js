const gpsSpeedDisplay = document.getElementById("gps_speed");
const speedDisplay = document.getElementById("speed");
const rpmDisplay = document.getElementById("rpm");
const throttleDisplay = document.getElementById("throttle");
const tempDisplay = document.getElementById("temp");
const modeDisplay = document.getElementById("mode");
const confidenceDisplay = document.getElementById("confidence");
const explanationDisplay = document.getElementById("explanation");

let index = 0;
let speedLabels = [];
let speedData = [];
let rpmLabels = [];
let rpmData = [];
let dynamicMaxRPM = 8000;

// -------- SPEED CHART --------
const speedChart = new Chart(
    document.getElementById("speedChart"),
    {
        type: "line",
        data: {
            labels: speedLabels,
            datasets: [{
                label: "Speed (km/h)",
                data: speedData,
                borderWidth: 2,
                tension: 0.4
            }]
        },
        options: {
            responsive: true,
            animation: false,
            scales: {
                y: { min: 0, max: 200 }
            }
        }
    }
);

// -------- RPM CHART --------
const rpmChart = new Chart(
    document.getElementById("rpmChart"),
    {
        type: "line",
        data: {
            labels: rpmLabels,
            datasets: [{
                label: "RPM",
                data: rpmData,
                borderWidth: 2,
                tension: 0.4
            }]
        },
        options: {
            responsive: true,
            animation: false,
            scales: {
                y: { min: 0, max: dynamicMaxRPM }
            }
        }
    }
);

// -------- SSE CONNECTION --------
const source = new EventSource("/api/stream");

source.onmessage = function (event) {
    try {
        const data = JSON.parse(event.data);

        // ---- Basic Telemetry ----
        const speed = Number(data.speed) || 0;
        const rpm = Number(data.rpm) || 0;
        const throttle = Number(data.throttle_pos) || 0;
        const temp = Number(data.coolant_temp) || 0;
        const gpsSpeed = Number(data.gps_speed) || 0;

        speedDisplay.innerText = speed.toFixed(1) + " km/h";
        rpmDisplay.innerText = rpm.toFixed(0);
        throttleDisplay.innerText = throttle.toFixed(1) + " %";
        tempDisplay.innerText = temp.toFixed(1) + " °C";
        gpsSpeedDisplay.innerText = gpsSpeed.toFixed(2) + " km/h";

        // ---- AI Data ----
        modeDisplay.innerText = data.driving_mode || "Unknown";
        confidenceDisplay.innerText =
            "Confidence: " + (Number(data.ai_confidence) || 0).toFixed(1) + " %";

        if (data.explanation) {
            explanationDisplay.innerText = data.explanation.join(", ");
        }

        // ---- Metrics ----
        const brakingIntensity = Number(data.braking_intensity) || 0;
        const corneringForce = Number(data.cornering_force) || 0;
        const jerkVariance = Number(data.jerk_variance) || 0;

        document.getElementById("braking_intensity").innerText =
            brakingIntensity.toFixed(1) + " %";

        document.getElementById("cornering_force").innerText =
            corneringForce.toFixed(3);

        document.getElementById("jerk_variance").innerText =
            jerkVariance.toFixed(3);

        // ---- MIL Indicator ----
        const milEl = document.getElementById("mil_status");
        if (milEl) {
            milEl.innerText = data.mil ? "ON ⚠" : "OFF";
        }

        // ---- Dynamic RPM Scaling ----
        if (data.max_rpm && data.max_rpm > dynamicMaxRPM) {
            dynamicMaxRPM = data.max_rpm + 500;
            rpmChart.options.scales.y.max = dynamicMaxRPM;
        }

        // ---- Charts Update ----
        speedLabels.push(index);
        speedData.push(speed);
        rpmLabels.push(index);
        rpmData.push(rpm);
        index++;

        if (speedLabels.length > 40) {
            speedLabels.shift();
            speedData.shift();
            rpmLabels.shift();
            rpmData.shift();
        }

        speedChart.update("none");
        rpmChart.update("none");

        // ---- Mode Color Coding ----
        if (data.driving_mode === "Smooth") {
            modeDisplay.style.color = "#00ff88";
        } else if (data.driving_mode === "Normal") {
            modeDisplay.style.color = "#ffff00";
        } else if (data.driving_mode === "Aggressive") {
            modeDisplay.style.color = "#ff8800";
        } else {
            modeDisplay.style.color = "#ff0000";
        }

    } catch (err) {
        console.error("Dashboard update error:", err);
    }
};

source.onerror = function () {
    console.error("SSE connection lost");
};