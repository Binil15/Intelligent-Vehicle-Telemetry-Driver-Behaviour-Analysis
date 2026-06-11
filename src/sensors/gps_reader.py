import serial
import threading
import time

latest_gps_data = {}
_gps_lock = threading.Lock()

previous_lat = None
previous_lon = None


def convert_to_degrees(raw_value, direction):
    """Convert NMEA raw coordinate to decimal degrees.

    Latitude  format: DDMM.mmm  (2-digit degrees)
    Longitude format: DDDMM.mmm (3-digit degrees)
    """
    if not raw_value or len(raw_value) < 4:
        return None

    # Longitude (E/W) has 3-digit degrees; latitude (N/S) has 2-digit degrees
    deg_chars = 3 if direction in ('E', 'W') else 2
    degrees = float(raw_value[:deg_chars])
    minutes = float(raw_value[deg_chars:])
    result = degrees + (minutes / 60)

    if direction in ['S', 'W']:
        result *= -1

    return result


def gps_loop():
    global latest_gps_data, previous_lat, previous_lon

    ser = None
    while ser is None:
        try:
            ser = serial.Serial("/dev/serial0", baudrate=9600, timeout=1)
        except Exception as e:
            print("[GPS] Serial connection failed:", e, "— retrying in 5s")
            time.sleep(5)

    print("[GPS] GPS thread started")

    while True:
        try:
            line = ser.readline().decode("utf-8", errors="ignore").strip()

            if line.startswith("$GPRMC"):
                parts = line.split(",")

                if parts[2] == "A":
                    lat = convert_to_degrees(parts[3], parts[4])
                    lon = convert_to_degrees(parts[5], parts[6])

                    speed_knots = float(parts[7]) if parts[7] else 0
                    speed_kmh = speed_knots * 1.852

                    # 🚗 Stronger deadzone to remove jitter
                    if speed_kmh < 3.0:
                        speed_kmh = 0

                    previous_lat = lat
                    previous_lon = lon

                    gps_data = {
                        "gps_lat": lat,
                        "gps_lon": lon,
                        "gps_speed": round(speed_kmh, 2),
                        "gps_valid": True,
                        "gps_timestamp": time.time()
                    }

                    with _gps_lock:
                        latest_gps_data.update(gps_data)

                else:
                    with _gps_lock:
                        latest_gps_data.update({"gps_valid": False})

        except Exception as e:
            print("[GPS] Read error:", e)

        time.sleep(0.1)


def start_gps_reader():
    threading.Thread(target=gps_loop, daemon=True).start()


def get_latest_gps():
    with _gps_lock:
        return dict(latest_gps_data)