import cv2
import mediapipe as mp
import time
import math
import os

from dotenv import load_dotenv
from twilio.rest import Client


# ============================================================
# LOAD ENVIRONMENT VARIABLES
# ============================================================

load_dotenv(
    dotenv_path=os.path.join(os.path.dirname(__file__), ".env")
)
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

ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")

WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM")
WHATSAPP_TO = os.getenv("TWILIO_WHATSAPP_TO")

CONTENT_SID = os.getenv("TWILIO_WHATSAPP_CONTENT_SID")


# ============================================================
# ALARM FUNCTION
# ============================================================

try:
    import winsound

    def play_alarm():
        """Play an alarm beep on Windows."""
        winsound.Beep(2500, 500)

except ImportError:

    def play_alarm():
        """Fallback terminal bell for other platforms."""
        print("\a", end="", flush=True)


# ============================================================
# EMERGENCY WHATSAPP FUNCTION
# ============================================================


def send_whatsapp_alert(
    account_sid,
    auth_token,
    whatsapp_from,
    whatsapp_to,
    content_sid
):
    print("Checking WhatsApp configuration:")

    print("Account SID:", bool(account_sid))
    print("Auth Token:", bool(auth_token))
    print("WhatsApp From:", bool(whatsapp_from))
    print("WhatsApp To:", bool(whatsapp_to))
    print("Content SID:", bool(content_sid))

    if not all([
        account_sid,
        auth_token,
        whatsapp_from,
        whatsapp_to,
        content_sid
    ]):
        print("ERROR: WhatsApp configuration is incomplete.")
        return False

    try:
        client = Client(account_sid, auth_token)

        message = client.messages.create(
            from_=whatsapp_from,
            to=whatsapp_to,
            content_sid=content_sid
        )

        print("WhatsApp alert submitted successfully!")
        print("Message SID:", message.sid)

        return True

    except Exception as error:
        print("ERROR: WhatsApp alert failed.")
        print("Details:", error)

        return False



# ============================================================
# MEDIAPIPE FACE MESH INITIALIZATION
# ============================================================

mp_face_mesh = mp.solutions.face_mesh

face_mesh = mp_face_mesh.FaceMesh(
    max_num_faces=1,
    refine_landmarks=True,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
)


# ============================================================
# EUCLIDEAN DISTANCE FUNCTION
# ============================================================

def euclidean_dist(point1, point2):

    return math.hypot(
        point1.x - point2.x,
        point1.y - point2.y
    )


# ============================================================
# EYE ASPECT RATIO FUNCTION
# ============================================================

def get_ear(landmarks, eye_indices):

    # Vertical distances
    v1 = euclidean_dist(
        landmarks[eye_indices[1]],
        landmarks[eye_indices[5]]
    )

    v2 = euclidean_dist(
        landmarks[eye_indices[2]],
        landmarks[eye_indices[4]]
    )

    # Horizontal distance
    h = euclidean_dist(
        landmarks[eye_indices[0]],
        landmarks[eye_indices[3]]
    )

    # Avoid division by zero
    if h == 0:
        return 0.0

    # Calculate Eye Aspect Ratio
    ear = (v1 + v2) / (2.0 * h)

    return ear


# ============================================================
# EYE LANDMARK INDICES
# ============================================================

LEFT_EYE = [
    362, 385, 387,
    263, 373, 380
]

RIGHT_EYE = [
    33, 160, 158,
    133, 153, 144
]


# ============================================================
# DROWSINESS SETTINGS
# ============================================================

# EAR below this value indicates possible eye closure
EAR_THRESHOLD = 0.21

# Trigger the alarm after 5 seconds
DROWSY_TIME_LIMIT = 5.0

# Attempt to send an emergency SMS after 10 seconds
EMERGENCY_TIME_LIMIT = 10.0

# Track when the eyes first close
closed_start_time = None

# Prevent duplicate alerts during one incident
emergency_alert_sent = False


# ============================================================
# START WEBCAM
# ============================================================

cap = cv2.VideoCapture(0)

if not cap.isOpened():

    print("ERROR: Could not open webcam.")

else:

    print("Driver Safety Monitor started.")
    print("Press Q to quit.")

    try:

        # ====================================================
        # MAIN LOOP
        # ====================================================

        while cap.isOpened():

            ret, frame = cap.read()

            if not ret:
                print("ERROR: Could not read webcam frame.")
                break

            # Mirror the webcam image
            frame = cv2.flip(frame, 1)

            # Convert BGR to RGB
            rgb_frame = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2RGB
            )

            # Process the frame using MediaPipe
            results = face_mesh.process(rgb_frame)

            # Default display status
            face_detected = False

            # =================================================
            # FACE DETECTION
            # =================================================

            if results.multi_face_landmarks:

                face_detected = True

                for face_landmarks in results.multi_face_landmarks:

                    landmarks = face_landmarks.landmark

                    # -----------------------------------------
                    # CALCULATE EAR FOR BOTH EYES
                    # -----------------------------------------

                    left_ear = get_ear(
                        landmarks,
                        LEFT_EYE
                    )

                    right_ear = get_ear(
                        landmarks,
                        RIGHT_EYE
                    )

                    avg_ear = (
                        left_ear + right_ear
                    ) / 2.0

                    # -----------------------------------------
                    # DISPLAY EAR VALUE
                    # -----------------------------------------

                    cv2.putText(
                        frame,
                        f"EAR: {avg_ear:.2f}",
                        (30, 35),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 255, 0),
                        2
                    )

                    # -----------------------------------------
                    # EYE CLOSURE DETECTION
                    # -----------------------------------------

                    if avg_ear < EAR_THRESHOLD:

                        # Start the timer when eyes close
                        if closed_start_time is None:

                            closed_start_time = time.time()

                        # Calculate duration of eye closure
                        elapsed_time = (
                            time.time() - closed_start_time
                        )

                        # Display eye closure duration
                        cv2.putText(
                            frame,
                            f"Eyes Closed: {elapsed_time:.1f}s",
                            (30, 75),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.8,
                            (0, 165, 255),
                            2
                        )

                        # -------------------------------------
                        # DROWSINESS ALARM
                        # -------------------------------------

                        if elapsed_time >= DROWSY_TIME_LIMIT:

                            cv2.putText(
                                frame,
                                "WARNING: WAKE UP!",
                                (30, 120),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.9,
                                (0, 0, 255),
                                3
                            )

                            # Play the alarm
                            play_alarm()

                        # -------------------------------------
                        # EMERGENCY SMS ALERT
                        # -------------------------------------

                        if (
                            elapsed_time >= EMERGENCY_TIME_LIMIT
                            and not emergency_alert_sent
                        ):

                            cv2.putText(
                                frame,
                                "EMERGENCY ALERT TRIGGERED!",
                                (30, 165),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.7,
                                (0, 0, 255),
                                2
                            )

                            # Set the flag before sending so
                            # the program doesn't retry each frame
                            emergency_alert_sent = True

                            print(
                                "Prolonged eye closure detected. "
                                "Attempting emergency notification..."
                            )

                            print("Checking values before function call:")
                            print("ACCOUNT_SID:", bool(ACCOUNT_SID))
                            print("AUTH_TOKEN:", bool(AUTH_TOKEN))
                            print("WHATSAPP_FROM:", bool(WHATSAPP_FROM))
                            print("WHATSAPP_TO:", bool(WHATSAPP_TO))
                            print("CONTENT_SID:", bool(CONTENT_SID))

                            send_whatsapp_alert(
                                ACCOUNT_SID,
                                AUTH_TOKEN,
                                WHATSAPP_FROM,
                                WHATSAPP_TO,
                                CONTENT_SID
                            )

                    else:

                        # -------------------------------------
                        # EYES OPENED: RESET INCIDENT
                        # -------------------------------------

                        closed_start_time = None
                        emergency_alert_sent = False

                        cv2.putText(
                            frame,
                            "Status: ACTIVE",
                            (30, 75),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.8,
                            (0, 255, 0),
                            2
                        )

            # =================================================
            # NO FACE DETECTED
            # =================================================

            else:

                cv2.putText(
                    frame,
                    "WARNING: FACE NOT DETECTED",
                    (30, 35),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 0, 255),
                    2
                )

                # Reset the closure timer when the face
                # disappears to avoid treating missing data
                # as confirmed eye closure.
                closed_start_time = None

                emergency_alert_sent = False

            # =================================================
            # DISPLAY VIDEO
            # =================================================

            cv2.imshow(
                "Driver Safety Monitor",
                frame
            )

            # Press Q to exit
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    finally:

        # ====================================================
        # CLEANUP
        # ====================================================

        cap.release()
        cv2.destroyAllWindows()
        face_mesh.close()

        print("Driver Safety Monitor stopped.")
