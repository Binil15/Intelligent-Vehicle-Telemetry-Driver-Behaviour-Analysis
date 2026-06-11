import serial
import time

# Open serial connection
ser = serial.Serial("/dev/serial0", baudrate=9600, timeout=1)

print("Reading GPS data...\n")

while True:
    line = ser.readline().decode("utf-8", errors="ignore").strip()
    
    if line.startswith("$GPGGA") or line.startswith("$GPRMC"):
        print(line)
    
    time.sleep(0.1)
