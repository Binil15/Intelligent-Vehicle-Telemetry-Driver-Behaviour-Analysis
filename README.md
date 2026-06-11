# Intelligent Vehicle Telemetry & Driver Behaviour Analysis System (VTA)

An advanced, Raspberry Pi-based real-time vehicle monitoring, sensor fusion, and AI-powered driving behavior analysis platform. By integrating raw **OBD-II Bluetooth telemetry**, a **GPS receiver**, and an **MPU6050 IMU sensor**, VTA fuses streaming sensor data to detect vehicle motion states and classify driving safety in real time. Following each journey, the system automatically evaluates driving performance using a hybrid Rule/Machine Learning classifier and generates detailed, AI-driven feedback reports via LLM inference.

---

## 📸 Key Features

- 📊 **Real-Time Telemetry Stream**: Server-Sent Events (SSE) push live vehicle stats (RPM, Speed, Throttle Position, Coolant Temp, Accelerometer G-forces) directly to a modern, dark-themed responsive dashboard.
- 📡 **Sensor Fusion Engine**: Combines OBD-II speed readings, GPS speed/coordinates, and IMU linear acceleration using statistical smoothing to determine precise motion states (`STATIONARY`, `ACCELERATING`, `CRUISING`, `COASTING`, `BRAKING`).
- 🤖 **Hybrid AI Behaviour Classifier**:
  - **Rule-Based Engine**: Real-time safeguards that instantaneously catch extreme maneuvers (e.g., RPM > 4000, high lateral cornering force > 0.3g, extreme braking intensity).
  - **Random Forest Classifier**: Trained on synthetic datasets mapping multi-dimensional features to classify driving modes into `Smooth`, `Normal`, `Aggressive`, or `Rash`.
- 🗂 **Automated Trip Logging & AI Reports**:
  - Automatically detects trips when the engine starts (RPM >= 300) and terminates them when the engine stops (RPM < 100 for 5 seconds).
  - Processes post-trip aggregates (averages, maximums, event counts) and uses LLM integration (**Llama-3-8B-Instruct** via Hugging Face Hub) to output a safe driving score (0-100), overall verdict, highlights, concerns, and tailored recommendations.
  - Staggered retry worker automatically picks up and processes any unanalyzed trips from previous sessions in the event of an unexpected shutdown.
- 🔧 **DTC Engine Diagnostics**: Reads Diagnostic Trouble Codes (DTC), displays MIL (Malfunction Indicator Lamp) status, logs historical faults, classifies severity, and provides repair suggestions.
- 📄 **PDF Document Export**: Generates professional PDF reports for both vehicle diagnostic scans and trip summary performance reports using ReportLab.

---

## 📐 System Architecture

The following block diagram represents the data flow from physical sensors up to the user-facing web dashboard and PDF generators:

```mermaid
graph TD
    %% Hardware Inputs
    A[OBD-II Adapter via Bluetooth] -->|Speed, RPM, Throttle, Coolant| D[OBD Loop Reader Thread]
    B[GPS Module via UART /dev/serial0] -->|NMEA Sentences| E[GPS Reader Thread]
    C[IMU MPU6050 via I2C] -->|Raw Accel & Gyro| F[IMU Reader Thread]

    %% Internal Processing & Fusion
    E -->|GPS Coordinates & Speed| G[Sensor Fusion Engine]
    F -->|Raw / Calibrated Accel| G
    D -->|OBD Telemetry Data| G
    G -->|Fused Speed, Motion States, Jerk & Braking| H[Telemetry Dispatcher]

    %% Real-time Inference
    H -->|Fused Telemetry Snapshot| I[Hybrid AI Engine]
    I -->|Rule Engine / ML RandomForest| J[Driver Behavior Label & Confidence]
    J --> H

    %% Output Targets
    H -->|Trip Feed Snaps| K[Trip Recorder Module]
    H -->|Live Stream Endpoint| L[Flask Server SSE Route]
    L -->|JSON SSE Stream| M[Web Dashboard UI]

    %% Trip Reports & Export
    K -->|On Engine Stop| N[(Trip Data JSON Files)]
    N -->|HuggingFace Hub API| O[AI Report Generator Llama-3]
    O -->|Safety Score & Narrative| N
    N -->|ReportLab Builder| P[PDF Trip Summary Export]

    %% DTC Route
    A -->|GET_DTC Query| Q[DTC Manager]
    Q -->|Severity & Repair Map| R[Diagnostic UI]
    Q -->|ReportLab Builder| S[PDF DTC Scan Export]
    
    style A fill:#1a2230,stroke:#00e5c8,stroke-width:2px;
    style B fill:#1a2230,stroke:#00e5c8,stroke-width:2px;
    style C fill:#1a2230,stroke:#00e5c8,stroke-width:2px;
    style G fill:#0e1318,stroke:#f7c948,stroke-width:2px;
    style I fill:#0e1318,stroke:#e8445a,stroke-width:2px;
    style O fill:#0e1318,stroke:#00e5c8,stroke-width:2px;
    style M fill:#080c10,stroke:#5a6880,stroke-width:1px;
```

---

## 🔌 Hardware Setup & Wiring

The VTA platform is optimized to run on a **Raspberry Pi 3/4/5**. 

### 1. Pin Configuration (MPU6050 & GPS Module)
Connect the sensors directly to the Raspberry Pi's physical GPIO header pins:

| Sensor Device | Sensor Pin | Raspberry Pi GPIO Pin | Physical Pin No. |
| :--- | :--- | :--- | :--- |
| **MPU6050 IMU** | VCC | 3.3V Power | Pin 1 |
| | GND | Ground | Pin 6 |
| | SDA | I2C1 SDA (SDA.1) | Pin 3 |
| | SCL | I2C1 SCL (SCL.1) | Pin 5 |
| **GPS Module** | VCC | 5V Power / 3.3V Power | Pin 2 or Pin 4 |
| | GND | Ground | Pin 9 or Pin 14 |
| | TX | UART RXD0 (GPIO 15) | Pin 10 |
| | RX | UART TXD0 (GPIO 14) | Pin 8 |

### 2. OBD-II Bluetooth Setup
Plug in your ELM327 Bluetooth OBD-II adapter to the vehicle's OBD port. On your Raspberry Pi, pair and bind the Bluetooth serial connection to a serial interface:
```bash
# Scan for Bluetooth devices to get the MAC address of the OBD adapter
hcitool scan

# Pair the device (replace MAC address with your ELM327 address)
bluetoothctl pair XX:XX:XX:XX:XX:XX

# Bind the device to /dev/rfcomm0
sudo rfcomm bind rfcomm0 XX:XX:XX:XX:XX:XX
```

---

## 🛠 Prerequisites & Installation

### 1. Enable Hardware Interfaces on Raspberry Pi
Launch the Raspberry Pi configuration CLI:
```bash
sudo raspi-config
```
Navigate to **Interfacing Options**:
- Enable **I2C**.
- Enable **Serial Port**: Choose **No** to "Would you like a login shell to be accessible over serial?" and **Yes** to "Would you like the serial port hardware to be enabled?".
- Save and reboot the Raspberry Pi: `sudo reboot`.

Verify the MPU6050 is detected on the I2C bus (should show up at address `0x68`):
```bash
sudo apt-get install -y i2c-tools
i2cdetect -y 1
```

### 2. Clone the Repository & Install Dependencies
Clone this workspace and install the required Python libraries listed in `requirements.txt`:
```bash
git clone https://github.com/Adidev-33/Intelligent-vehicle-telemetry-and-driver-behaviour-analysis.git
cd Intelligent-vehicle-telemetry-and-driver-behaviour-analysis

# Install dependency packages
pip install -r requirements.txt
```

### 3. Configure API Credentials
VTA utilizes HuggingFace's Inference API for generating natural language driver reports.
Create a `.env` file in the root directory (in the same folder as `config.py` and `train_model.py`):
```env
HUGGINGFACE_API_KEY=your_huggingface_api_token_here
```

---

## 🏃 How to Run the System

Before executing the web application, a local driving classifier model must be generated and trained.

### Step 1: Generate the Synthetic Dataset
Run the data generator to create a baseline driving behaviors dataset (`data/training_data.csv`) mapped with labels (`Smooth`, `Normal`, `Aggressive`, `Rash`):
```bash
python generate_dataset.py
```

### Step 2: Train the Classifier Model
Train the Random Forest classifier on the generated dataset and export the trained model binaries (`models/driving_model.pkl`):
```bash
python train_model.py
```

### Step 3: Run the VTA Flask Web Server
Run the Flask server. The server automatically launches secondary background threads to poll OBD telemetry, parse GPS location streams, calibrate IMU offsets, and manage automated trip recordings.
```bash
python src/main.py
```
*The web interface will be served locally at `http://localhost:5000` (or the IP address of your Raspberry Pi).*

---

## 🌐 API Reference

VTA exposes a set of REST endpoints under the `/api` prefix, as well as a Server-Sent Events (SSE) telemetry stream.

### OBD connection Control
- **`GET /api/obd/status`**: Returns current OBD connection state, port mapping, and flags.
- **`POST /api/obd/connect`**: Asynchronously attempts to establish a connection with `/dev/rfcomm0`.
- **`POST /api/obd/disconnect`**: Disconnects from the serial OBD-II channel.

### Live Telemetry Streaming
- **`GET /api/stream`**: Establishes a Server-Sent Events (SSE) channel pushing consolidated JSON telemetry payloads every 0.3 seconds.
- **`GET /api/debug/imu`**: Simple endpoint returning real-time IMU, acceleration, motion states, and fusion confidence parameters.

### Diagnostic Trouble Codes (DTC)
- **`GET /api/dtc`**: Queries the OBD connection for active trouble codes.
- **`GET /api/dtc/history`**: Returns the history of logged trouble codes.
- **`GET /api/dtc/clear`**: Clears diagnostic trouble codes on the vehicle engine computer.
- **`GET /api/dtc/export`**: Compiles active trouble codes into a downloadable PDF report.

### Trip Analysis & Records
- **`POST /api/trip/start`**: Manually overrides and starts logging a new trip.
- **`POST /api/trip/stop`**: Ends the active trip logging session, saves snapshots, and queues analysis.
- **`GET /api/trip/status`**: Retrieves status parameters of the active recorder.
- **`GET /api/trips`**: Returns a list of all logged trips and summaries.
- **`GET /api/trips/<trip_id>`**: Returns detailed parameters of a specific trip.
- **`POST /api/trips/<trip_id>/reanalyze`**: Reprocesses statistics and runs the Hugging Face AI review again.
- **`GET /api/trips/<trip_id>/export`**: Compiles trip summary, safety charts, and LLM text analyses into a downloadable PDF report.

---

## 🛠 Tech Stack Details

- **Backend Logic**: Python 3, Flask, standard library threads.
- **Hardware Communication**:
  - `python-obd`: Interfacing with serial/Bluetooth ELM327 protocols.
  - `pyserial`: Reading NMEA-0183 sentences from UART GPS modules.
  - `smbus2`: Directly parsing registers on the I2C-connected MPU6050.
- **Data & AI Analytics**:
  - `numpy`, `pandas`: Statistical computations, standard deviation limits, and telemetry logging.
  - `scikit-learn`: Random Forest Classifier machine learning model.
  - `huggingface_hub`: API integration utilizing `meta-llama/Meta-Llama-3-8B-Instruct`.
- **Frontend Presentation**: HTML5, Vanilla JavaScript, CSS, Google Fonts.
---
## 👥 Authors & Contributors

This project was developed by:
- **Adidev Manoj**
- **Binil K Joseph**
- **Leah Ann Jacob**
- **Milindh Soman**