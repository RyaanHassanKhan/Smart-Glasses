import serial
import time

# Send UBX command for cold start
# UBX-CFG-RST: B5 62 06 04 04 00 FF FF 02 00 0E 61
cold_start_command = bytes.fromhex("B5 62 06 04 04 00 FF FF 02 00 0E 61")

try:
    print("?? Sending cold start command to NEO-6M...")
    with serial.Serial("/dev/serial0", baudrate=9600, timeout=1) as gps_serial:
        gps_serial.write(cold_start_command)
        time.sleep(1)
    print("? Cold start command sent. Now wait for GPS fix (may take ~1-2 mins in open sky).")
except Exception as e:
    print(f"? Error: {e}")
