import cv2
import numpy as np
import argparse
import tflite_runtime.interpreter as tflite
import time
import threading
import queue
import RPi.GPIO as GPIO
import os
import subprocess

# ========== GPIO PINS ==========
TRIG = 17
ECHO = 27
BTN_OBJ_DET = 16
BTN_GPS = 20
BTN_STOP = 21

GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)

GPIO.setup(TRIG, GPIO.OUT)
GPIO.setup(ECHO, GPIO.IN)

# GPS button (optional connection)
try:
    GPIO.setup(BTN_GPS, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    gps_button_available = True
except RuntimeError as e:
    print(f"⚠️ Could not set up GPS button: {e}")
    gps_button_available = False

# ========== TEXT-TO-SPEECH QUEUE ==========
tts_queue = queue.Queue()

def tts_worker():
    while True:
        message = tts_queue.get()
        if message == "EXIT":
            break
        os.system(f'espeak "{message}"')
        tts_queue.task_done()

tts_thread = threading.Thread(target=tts_worker, daemon=True)
tts_thread.start()

def speak(text):
    tts_queue.put(text)

# ========== ULTRASONIC SENSOR ==========
def measure_distance():
    GPIO.output(TRIG, True)
    time.sleep(0.00001)
    GPIO.output(TRIG, False)

    start = time.time()
    stop = time.time()

    while GPIO.input(ECHO) == 0:
        start = time.time()
    while GPIO.input(ECHO) == 1:
        stop = time.time()

    elapsed = stop - start
    distance = (elapsed * 34300) / 2
    return distance

def ultrasonic_loop():
    last_spoken = 0
    while True:
        dist = measure_distance()
        if dist < 50:
            now = time.time()
            if now - last_spoken >= 1:
                msg = f"Obstacle detected {int(dist)} centimeters away"
                print(f"📏 {msg}")
                speak(msg)
                last_spoken = now
        time.sleep(0.1)

# ========== GPS BUTTON CALLBACK ==========
def gps_button_callback(channel):
    print("📍 GPS button pressed. Running gps_tracking.py for 60 seconds...")
    speak("GPS tracking started for one minute.")
    subprocess.Popen(["python3", "gps_tracking.py"])
    time.sleep(60)
    speak("GPS tracking completed.")

# ========== OBJECT DETECTION ==========
def load_labels(label_path):
    with open(label_path, 'r') as f:
        lines = f.readlines()
    labels = {}
    for line in lines:
        parts = line.strip().split(maxsplit=1)
        if len(parts) == 2:
            labels[int(parts[0])] = parts[1]
    return labels

def detect_objects(interpreter, input_image, input_details, output_details, threshold=0.5):
    input_data = np.expand_dims(input_image, axis=0).astype(np.uint8)
    interpreter.set_tensor(input_details[0]['index'], input_data)
    interpreter.invoke()

    boxes = interpreter.get_tensor(output_details[0]['index'])[0]
    classes = interpreter.get_tensor(output_details[1]['index'])[0]
    scores = interpreter.get_tensor(output_details[2]['index'])[0]

    return boxes, classes, scores

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', required=True, help='Path to .tflite model')
    parser.add_argument('--label', help='Path to label file')
    args = parser.parse_args()

    labels = load_labels(args.label) if args.label else {}

    cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)

    if not cap.isOpened():
        print("❌ Failed to grab frame")
        return

    interpreter = tflite.Interpreter(model_path=args.model)
    interpreter.allocate_tensors()
    input_details = interpreter.get_input_details()
    output_details = interpreter.get_output_details()
    input_height = input_details[0]['shape'][1]
    input_width = input_details[0]['shape'][2]

    print("✅ Starting detection...")
    speak("Good morning. Object detection is now enabled.")
    threading.Thread(target=ultrasonic_loop, daemon=True).start()

    if gps_button_available:
        try:
            GPIO.add_event_detect(BTN_GPS, GPIO.FALLING, callback=gps_button_callback, bouncetime=300)
        except RuntimeError as e:
            print(f"⚠️ Button event setup failed: {e}")

    last_spoken_objects = {}

    while True:
        ret, frame = cap.read()
        if not ret:
            print("❌ Failed to grab frame")
            continue

        img_resized = cv2.resize(frame, (input_width, input_height))
        input_image = cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGB)

        boxes, classes, scores = detect_objects(interpreter, input_image, input_details, output_details)

        current_time = time.time()

        for i in range(len(scores)):
            if scores[i] > 0.5:
                ymin, xmin, ymax, xmax = boxes[i]
                class_id = int(classes[i])
                label = labels.get(class_id, 'object')
                confidence = scores[i]

                print(f"🎯 Detected: {label} ({confidence:.2f})")

                last_time = last_spoken_objects.get(label, 0)
                if current_time - last_time >= 3:
                    speak(f"You can see a {label}")
                    last_spoken_objects[label] = current_time

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    tts_queue.put("EXIT")
    tts_thread.join()
    GPIO.cleanup()

if __name__ == '__main__':
    main()
