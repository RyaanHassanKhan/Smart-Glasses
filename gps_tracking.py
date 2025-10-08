import serial
import time
import requests

# ==== Telegram Bot Config ====
BOT_TOKEN = '7322660177:AAGef3B6ixceTFl-7I_nEjbIopHGLvwweJQ'
CHAT_ID = '-4684886955'

def send_telegram_message(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {'chat_id': CHAT_ID, 'text': message}
    try:
        requests.post(url, data=payload)
        print(f"✅ Sent to Telegram: {message}")
    except Exception as e:
        print(f"❌ Telegram error: {e}")

# ==== GPS Function ====
def get_gps_coordinates():
    try:
        gps_serial = serial.Serial("/dev/serial0", baudrate=9600, timeout=1)
        while True:
            data = gps_serial.readline().decode('ascii', errors='replace')
            if "$GNRMC" in data or "$GPRMC" in data:
                parts = data.split(',')
                if parts[2] == 'A':  # 'A' = valid
                    lat = convert_to_degrees(parts[3], parts[4], is_latitude=True)
                    lon = convert_to_degrees(parts[5], parts[6], is_latitude=False)
                    return lat, lon
    except Exception as e:
        print(f"❌ GPS read error: {e}")
        return None, None

def convert_to_degrees(raw, direction, is_latitude=True):
    try:
        if not raw or raw == '':
            return None
        deg_len = 2 if is_latitude else 3
        degrees = float(raw[:deg_len])
        minutes = float(raw[deg_len:]) / 60
        coord = degrees + minutes
        if direction in ['S', 'W']:
            coord = -coord
        return round(coord, 6)
    except:
        return None

# ==== Start GPS Tracking ====
send_telegram_message("📡 GPS tracking has started. Sending your location shortly...")

while True:
    lat, lon = get_gps_coordinates()
    if lat and lon:
        maps_link = f"https://maps.google.com/?q={lat},{lon}"
        send_telegram_message(f"📍 Current Location:\n{maps_link}")
    else:
        print("📡 Waiting for GPS fix...")
    time.sleep(10)
