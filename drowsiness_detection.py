import cv2
import mediapipe as mp
import time
import math
import os
import threading
from dotenv import load_dotenv
from twilio.rest import Client
from flask import Flask, Response, jsonify
from flask_cors import CORS

# ============================================================
# LOAD ENVIRONMENT VARIABLES
# ============================================================
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))
ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM")
WHATSAPP_TO = os.getenv("TWILIO_WHATSAPP_TO")
CONTENT_SID = os.getenv("TWILIO_WHATSAPP_CONTENT_SID")

print("Account SID:", bool(ACCOUNT_SID))
print("Auth Token:", bool(AUTH_TOKEN))
print("WhatsApp From:", bool(WHATSAPP_FROM))
print("WhatsApp To:", bool(WHATSAPP_TO))
print("Content SID:", bool(CONTENT_SID))

# ============================================================
# ALARM FUNCTION (NON-BLOCKING)
# ============================================================
try:
    import winsound
    def _beep():
        winsound.Beep(2500, 500)
except ImportError:
    def _beep():
        print("\a", end="", flush=True)

alarm_active = False
def play_alarm_async():
    global alarm_active
    if alarm_active:
        return
    alarm_active = True
    def run():
        global alarm_active
        _beep()
        alarm_active = False
    threading.Thread(target=run, daemon=True).start()

# ============================================================
# EMERGENCY WHATSAPP FUNCTION (NON-BLOCKING)
# ============================================================
def send_whatsapp_async():
    if not all([ACCOUNT_SID, AUTH_TOKEN, WHATSAPP_FROM, WHATSAPP_TO, CONTENT_SID]):
        print("ERROR: WhatsApp configuration is incomplete.")
        return

    def run():
        try:
            client = Client(ACCOUNT_SID, auth_token=AUTH_TOKEN)
            message = client.messages.create(
                from_=WHATSAPP_FROM,
                to=WHATSAPP_TO,
                content_sid=CONTENT_SID
            )
            print("WhatsApp alert submitted successfully!")
            print("Message SID:", message.sid)
        except Exception as error:
            print("ERROR: WhatsApp alert failed.")
            print("Details:", error)

    threading.Thread(target=run, daemon=True).start()

# ============================================================
# MEDIAPIPE FACE MESH INITIALIZATION
# ============================================================
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles
mp_face_mesh = mp.solutions.face_mesh
face_mesh = mp_face_mesh.FaceMesh(
    
    max_num_faces=1,
    refine_landmarks=True,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
)

# ============================================================
# EYE ASPECT RATIO & SETTINGS
# ============================================================
LEFT_EYE = [362, 385, 387, 263, 373, 380]
RIGHT_EYE = [33, 160, 158, 133, 153, 144]

EAR_THRESHOLD = 0.21
DROWSY_TIME_LIMIT = 3.0
EMERGENCY_TIME_LIMIT = 6.0

def euclidean_dist(point1, point2):
    return math.hypot(point1.x - point2.x, point1.y - point2.y)

def get_ear(landmarks, eye_indices):
    v1 = euclidean_dist(landmarks[eye_indices[1]], landmarks[eye_indices[5]])
    v2 = euclidean_dist(landmarks[eye_indices[2]], landmarks[eye_indices[4]])
    h = euclidean_dist(landmarks[eye_indices[0]], landmarks[eye_indices[3]])
    return 0.0 if h == 0 else (v1 + v2) / (2.0 * h)

# ============================================================
# SHARED STATE FOR THE WEB DASHBOARD
# ============================================================
state = {
    "status": "NO_FACE",
    "ear": 0.0,
    "closed_time": 0.0,
    "alerts": 0,
    "whatsapp_sent": False,
    "logs": []
}

closed_start_time = None
emergency_alert_sent = False
drowsy_counted = False

def generate_frames():
    global closed_start_time, emergency_alert_sent, drowsy_counted
    cap = cv2.VideoCapture(1)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    if not cap.isOpened():
        print("ERROR: Could not open webcam.")
        return

    try:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            frame = cv2.flip(frame, 1)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = face_mesh.process(rgb_frame)

            if results.multi_face_landmarks:
                landmarks = results.multi_face_landmarks[0].landmark
                left_ear = get_ear(landmarks, LEFT_EYE)
                right_ear = get_ear(landmarks, RIGHT_EYE)
                avg_ear = (left_ear + right_ear) / 2.0
                state["ear"] = round(avg_ear, 2)
                face_landmarks = results.multi_face_landmarks[0]

                # Draw full face mesh mask
                mp_drawing.draw_landmarks(
                    image=frame,
                    landmark_list=face_landmarks,
                    connections=mp_face_mesh.FACEMESH_TESSELATION,
                    landmark_drawing_spec=None,
                    connection_drawing_spec=mp_drawing_styles.get_default_face_mesh_tesselation_style()
                )

                cv2.putText(frame, f"EAR: {avg_ear:.2f}", (30, 35),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

                if avg_ear < EAR_THRESHOLD:
                    if closed_start_time is None:
                        closed_start_time = time.time()
                    elapsed_time = time.time() - closed_start_time
                    state["closed_time"] = round(elapsed_time, 1)

                    cv2.putText(frame, f"Eyes Closed: {elapsed_time:.1f}s", (30, 75),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 165, 255), 2)

                    if elapsed_time >= DROWSY_TIME_LIMIT:
                        state["status"] = "DROWSY"
                        cv2.putText(frame, "WARNING: WAKE UP!", (30, 120),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 3)
                        if not drowsy_counted:
                            drowsy_counted = True
                            state["alerts"] += 1
                            state["logs"].insert(
                                0, f"{time.strftime('%H:%M:%S')} — Drowsiness detected (EAR {avg_ear:.2f})"
                            )
                        play_alarm_async()
                    else:
                        state["status"] = "CAUTION"

                    if elapsed_time >= EMERGENCY_TIME_LIMIT and not emergency_alert_sent:
                        emergency_alert_sent = True
                        state["whatsapp_sent"] = True
                        state["logs"].insert(
                            0, f"{time.strftime('%H:%M:%S')} — WhatsApp emergency alert sent"
                        )
                        cv2.putText(frame, "EMERGENCY ALERT TRIGGERED!", (30, 165),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                        send_whatsapp_async()
                else:
                    closed_start_time = None
                    emergency_alert_sent = False
                    drowsy_counted = False
                    state["closed_time"] = 0.0
                    state["whatsapp_sent"] = False
                    state["status"] = "ACTIVE"
                    cv2.putText(frame, "Status: ACTIVE", (30, 75),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            else:
                closed_start_time = None
                emergency_alert_sent = False
                drowsy_counted = False
                state["closed_time"] = 0.0
                state["ear"] = 0.0
                state["whatsapp_sent"] = False
                state["status"] = "NO_FACE"
                cv2.putText(frame, "WARNING: FACE NOT DETECTED", (30, 35),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

            _, buffer = cv2.imencode(".jpg", frame)
            yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n")
    finally:
        cap.release()

# ============================================================
# FLASK SERVER
# ============================================================
app = Flask(__name__)
CORS(app)

@app.route("/video_feed")
def video_feed():
    return Response(generate_frames(), mimetype="multipart/x-mixed-replace; boundary=frame")

@app.route("/status")
def status():
    return jsonify(state)

if __name__ == "__main__":
    print("Backend running at http://127.0.0.1:5000")
    print("Now open index.html in your browser.")
    app.run(host="127.0.0.1", port=5000, debug=False)