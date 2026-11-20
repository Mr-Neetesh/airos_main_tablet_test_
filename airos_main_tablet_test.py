"""
AIR OS - Gesture Control Overlay
Updated: high-sensitivity scroll, more stable Air Tap, and pinch drag/drop.

TABLET TESTING:
- This version targets Windows 10/11 tablets or touchscreen laptops.
- It uses Tkinter + PyAutoGUI desktop APIs. It will NOT run directly on
  Android or iPadOS without a separate native port.
- Start with a normal desktop window open (Notepad is useful for keyboard tests).
- Keep your hand in view, about 40-60 cm from the camera.
- Test scroll first, then pinch drag/drop, then Air Tap.
- Press the EXIT icon at the bottom-right to close AirOS safely.

GESTURES:
1. Air Tap: raise index finger, push it slightly toward the camera, then release.
2. Drag/drop: pinch thumb + index to hold; open the pinch to release.
3. Scroll: raise index + middle fingers while ring finger remains down;
   move the two-finger pose up/down.
"""

import cv2
import mediapipe as mp
import pyautogui
import tkinter as tk
import threading
import time
import numpy as np

from collections import deque


# ============================================================
# 1. CONFIGURATION - ADJUST THESE VALUES DURING TABLET TESTING
# ============================================================

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0

SCREEN_W, SCREEN_H = pyautogui.size()

CAMERA_INDEX = 0
CAMERA_WIDTH = 960
CAMERA_HEIGHT = 720

# Cursor mapping: increase margin to reduce cursor reaching screen edges.
FRAME_MARGIN = 0.15

# Air Tap: slightly more conservative than the previous V2 to reduce
# accidental clicks caused by landmark Z jitter.
AIR_TAP_PUSH_THRESHOLD = 0.0050
AIR_TAP_RELEASE_THRESHOLD = -0.0040
AIR_TAP_COOLDOWN = 0.28
AIR_TAP_CONFIRM_FRAMES = 2
AIR_TAP_MAX_HOLD_SECONDS = 0.70
AIR_TAP_FLASH_SECONDS = 0.12

# Scroll: higher sensitivity than the previous 0.010 threshold / 1000 gain.
SCROLL_DEADZONE = 0.0035
SCROLL_GAIN = 1800.0
SCROLL_MAX_STEPS_PER_FRAME = 12

# Pinch drag/drop: hysteresis avoids rapid mouseDown/mouseUp flicker.
# Smaller distance = fingers closer. Start pinch below START; release above END.
PINCH_START_DISTANCE = 0.055
PINCH_RELEASE_DISTANCE = 0.075

# Adaptive cursor smoothing.
FAST_ALPHA = 0.90
MEDIUM_ALPHA = 0.65
SLOW_ALPHA = 0.25

# Camera / MediaPipe confidence.
MIN_DETECTION_CONFIDENCE = 0.65
MIN_TRACKING_CONFIDENCE = 0.65

# Drawing points are capped to prevent unlimited memory growth.
MAX_DRAW_POINTS = 12000


# ============================================================
# 2. THREAD STATE
# ============================================================

state_lock = threading.Lock()
stop_event = threading.Event()

cursor_x = SCREEN_W // 2
cursor_y = SCREEN_H // 2

show_hands = False
keyboard_visible = False
drawing_mode = False
hover_key = None

landmarks_store = []
draw_points = []
draw_color = "cyan"

tap_flash_until = 0.0


# ============================================================
# 3. CAMERA
# ============================================================

cap = cv2.VideoCapture(CAMERA_INDEX)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

if not cap.isOpened():
    raise RuntimeError(
        "AIR OS: Camera could not be opened. Check CAMERA_INDEX and camera permission."
    )


# ============================================================
# 4. MEDIAPIPE HAND TRACKING
# ============================================================

mp_hands = mp.solutions.hands

hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    model_complexity=0,
    min_detection_confidence=MIN_DETECTION_CONFIDENCE,
    min_tracking_confidence=MIN_TRACKING_CONFIDENCE
)


# ============================================================
# 5. ADAPTIVE CURSOR SMOOTHING
# ============================================================

class Smooth:
    def __init__(self):
        self.prev_x = None
        self.prev_y = None

    def reset(self):
        self.prev_x = None
        self.prev_y = None

    def run(self, x, y):
        if self.prev_x is None:
            self.prev_x = x
            self.prev_y = y
            return x, y

        dx = abs(x - self.prev_x)
        dy = abs(y - self.prev_y)
        speed = dx + dy

        if speed > 0.04:
            alpha = FAST_ALPHA
        elif speed > 0.015:
            alpha = MEDIUM_ALPHA
        else:
            alpha = SLOW_ALPHA

        new_x = self.prev_x + alpha * (x - self.prev_x)
        new_y = self.prev_y + alpha * (y - self.prev_y)

        self.prev_x = new_x
        self.prev_y = new_y
        return new_x, new_y


smooth = Smooth()


# ============================================================
# 6. TKINTER TRANSPARENT OVERLAY
# ============================================================

root = tk.Tk()
root.overrideredirect(True)
root.attributes("-topmost", True)
root.attributes("-transparentcolor", "black")
root.geometry(f"{SCREEN_W}x{SCREEN_H}+0+0")

canvas = tk.Canvas(
    root,
    width=SCREEN_W,
    height=SCREEN_H,
    bg="black",
    highlightthickness=0
)
canvas.pack()


# ============================================================
# 7. OVERLAY BUTTONS
# ============================================================

ICON_SIZE = 55
ICON_GAP = 10

exit_icon = (
    SCREEN_W - ICON_SIZE - 10,
    SCREEN_H - ICON_SIZE - 10,
    SCREEN_W - 10,
    SCREEN_H - 10
)

keyboard_icon = (
    SCREEN_W - ICON_SIZE * 2 - ICON_GAP - 10,
    SCREEN_H - ICON_SIZE - 10,
    SCREEN_W - ICON_SIZE - ICON_GAP - 10,
    SCREEN_H - 10
)

hands_icon = (
    SCREEN_W - ICON_SIZE * 3 - ICON_GAP * 2 - 10,
    SCREEN_H - ICON_SIZE - 10,
    SCREEN_W - ICON_SIZE * 2 - ICON_GAP * 2 - 10,
    SCREEN_H - 10
)

draw_icon = (
    SCREEN_W - ICON_SIZE * 4 - ICON_GAP * 3 - 10,
    SCREEN_H - ICON_SIZE - 10,
    SCREEN_W - ICON_SIZE * 3 - ICON_GAP * 3 - 10,
    SCREEN_H - 10
)


# ============================================================
# 8. ON-SCREEN KEYBOARD
# ============================================================

keyboard_layout = [
    ["ESC", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=", "BACK"],
    ["TAB", "Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P", "[", "]"],
    ["CTRL", "A", "S", "D", "F", "G", "H", "J", "K", "L", ";", "'", "ENTER"],
    ["SHIFT", "Z", "X", "C", "V", "B", "N", "M", ",", ".", "/", "SHIFT"],
    ["ALT", "SPACE", "ALT"]
]

key_rects = []


def press_key(key):
    """Send a key to the currently focused Windows application."""
    key_map = {
        "SPACE": "space",
        "BACK": "backspace",
        "ENTER": "enter",
        "ESC": "esc",
        "TAB": "tab",
        "CTRL": "ctrl",
        "SHIFT": "shift",
        "ALT": "alt"
    }

    try:
        if key in key_map:
            pyautogui.press(key_map[key])
        elif len(key) == 1:
            pyautogui.press(key.lower())
    except pyautogui.FailSafeException:
        pass


# ============================================================
# 9. AIR TAP V3 - STABLE PUSH / RELEASE STATE MACHINE
# ============================================================

depth_history = deque(maxlen=3)
velocity_history = deque(maxlen=3)

last_click_time = 0.0
tap_state = False
tap_started_at = 0.0
push_confirm_count = 0
release_confirm_count = 0
previous_filtered_z = None


def reset_air_tap():
    """Reset tap state when another gesture takes control or hand is lost."""
    global tap_state, push_confirm_count, release_confirm_count
    global previous_filtered_z

    depth_history.clear()
    velocity_history.clear()
    tap_state = False
    push_confirm_count = 0
    release_confirm_count = 0
    previous_filtered_z = None


def detect_air_tap(z):
    """
    Uses a short median filter, velocity averaging, and consecutive-frame
    confirmation. A click occurs only after a confirmed push followed by release.
    """
    global last_click_time, tap_state, tap_started_at
    global push_confirm_count, release_confirm_count
    global previous_filtered_z, tap_flash_until

    now = time.monotonic()

    depth_history.append(float(z))
    filtered_z = float(np.median(depth_history))

    if previous_filtered_z is None:
        previous_filtered_z = filtered_z
        return

    velocity = previous_filtered_z - filtered_z
    previous_filtered_z = filtered_z

    velocity_history.append(velocity)
    avg_velocity = float(np.mean(velocity_history))

    # Confirm the forward push over multiple frames to reduce noise clicks.
    if not tap_state:
        if avg_velocity > AIR_TAP_PUSH_THRESHOLD:
            push_confirm_count += 1
        else:
            push_confirm_count = 0

        if push_confirm_count >= AIR_TAP_CONFIRM_FRAMES:
            tap_state = True
            tap_started_at = now
            release_confirm_count = 0
            push_confirm_count = 0

    else:
        # Do not allow a held/noisy gesture to remain armed indefinitely.
        if now - tap_started_at > AIR_TAP_MAX_HOLD_SECONDS:
            tap_state = False
            release_confirm_count = 0
            push_confirm_count = 0
            return

        # Confirm the return/release movement over multiple frames.
        if avg_velocity < AIR_TAP_RELEASE_THRESHOLD:
            release_confirm_count += 1
        else:
            release_confirm_count = 0

        if release_confirm_count >= AIR_TAP_CONFIRM_FRAMES:
            if now - last_click_time >= AIR_TAP_COOLDOWN:
                with state_lock:
                    current_key = hover_key
                    keyboard_active = keyboard_visible

                if keyboard_active and current_key is not None:
                    press_key(current_key)
                else:
                    try:
                        pyautogui.click()
                    except pyautogui.FailSafeException:
                        pass

                tap_flash_until = now + AIR_TAP_FLASH_SECONDS
                last_click_time = now

            tap_state = False
            release_confirm_count = 0
            push_confirm_count = 0


# ============================================================
# 10. PINCH DETECTION + DRAG AND DROP
# ============================================================

drag_active = False


def pinch_distance(lm):
    """Normalized distance between thumb tip and index tip."""
    thumb = lm[4]
    index = lm[8]
    return float(np.hypot(thumb.x - index.x, thumb.y - index.y))


def handle_drag(lm):
    """
    Pinch hysteresis:
    - Start holding when distance falls below PINCH_START_DISTANCE.
    - Release only when distance rises above PINCH_RELEASE_DISTANCE.
    This makes drag/drop less jittery.
    """
    global drag_active

    distance = pinch_distance(lm)

    if not drag_active and distance < PINCH_START_DISTANCE:
        try:
            pyautogui.mouseDown()
            drag_active = True
        except pyautogui.FailSafeException:
            drag_active = False

    elif drag_active and distance > PINCH_RELEASE_DISTANCE:
        try:
            pyautogui.mouseUp()
        finally:
            drag_active = False


def release_drag():
    """Always release a held mouse button when tracking stops or hand is lost."""
    global drag_active

    if drag_active:
        try:
            pyautogui.mouseUp()
        except Exception:
            pass
        drag_active = False


# ============================================================
# 11. TWO-FINGER SCROLL - HIGHER SENSITIVITY
# ============================================================

prev_scroll_y = None
scroll_accumulator = 0.0


def is_two_finger_scroll_pose(lm):
    """
    Scroll pose: index and middle fingers raised, ring finger folded.
    Move the raised fingers up/down to scroll.
    """
    index_up = lm[8].y < lm[6].y
    middle_up = lm[12].y < lm[10].y
    ring_down = lm[16].y > lm[14].y
    return index_up and middle_up and ring_down


def handle_scroll(index_landmark, active):
    """
    Positive movement scrolls up; negative movement scrolls down.
    Fractional steps are accumulated so small movements are not discarded.
    """
    global prev_scroll_y, scroll_accumulator

    if not active:
        prev_scroll_y = None
        scroll_accumulator = 0.0
        return

    current_y = float(index_landmark.y)

    if prev_scroll_y is None:
        prev_scroll_y = current_y
        return

    # In image coordinates, y decreases when the hand moves upward.
    delta = prev_scroll_y - current_y
    prev_scroll_y = current_y

    if abs(delta) < SCROLL_DEADZONE:
        return

    # Higher gain makes scroll respond to smaller hand movements.
    scroll_accumulator += delta * SCROLL_GAIN

    steps = int(scroll_accumulator)

    if steps != 0:
        steps = max(
            -SCROLL_MAX_STEPS_PER_FRAME,
            min(SCROLL_MAX_STEPS_PER_FRAME, steps)
        )

        try:
            pyautogui.scroll(steps)
        except pyautogui.FailSafeException:
            pass

        scroll_accumulator -= steps


# ============================================================
# 12. DRAWING COLOR
# ============================================================

last_color_change = 0.0


def detect_color_change(lm):
    global draw_color, last_color_change

    now = time.monotonic()

    if now - last_color_change < 0.7:
        return

    index_up = lm[8].y < lm[6].y
    middle_up = lm[12].y < lm[10].y

    if index_up and middle_up:
        draw_color = str(np.random.choice([
            "cyan", "red", "yellow", "green", "magenta"
        ]))
        last_color_change = now


# ============================================================
# 13. DRAW CURSOR / ICONS / KEYBOARD / INK
# ============================================================

def draw_cursor(x, y):
    color = "red" if time.monotonic() < tap_flash_until else "#00ffff"
    radius = 8

    canvas.create_oval(
        x - radius * 3, y - radius * 3,
        x + radius * 3, y + radius * 3,
        outline=color, width=2
    )
    canvas.create_oval(
        x - radius, y - radius,
        x + radius, y + radius,
        fill=color, outline=""
    )


def draw_icons():
    icons = [
        (hands_icon, "HANDS", "#222222"),
        (keyboard_icon, "KEYS", "#222222"),
        (draw_icon, "DRAW", "#222222"),
        (exit_icon, "EXIT", "#900000")
    ]

    for rect, label, fill in icons:
        canvas.create_rectangle(*rect, fill=fill, outline="cyan")
        canvas.create_text(
            (rect[0] + rect[2]) // 2,
            (rect[1] + rect[3]) // 2,
            text=label,
            fill="white",
            font=("Arial", 10, "bold")
        )


def draw_keyboard():
    global key_rects

    with state_lock:
        visible = keyboard_visible
        current_hover = hover_key

    if not visible:
        key_rects = []
        return

    key_rects = []

    # Keep the keyboard within the screen on smaller Windows tablets.
    start_x = 20
    start_y = max(80, SCREEN_H - 320)
    key_h = 48
    gap = 5
    base_key_w = min(60, max(38, (SCREEN_W - 60) // 15))

    for row_index, row in enumerate(keyboard_layout):
        x = start_x

        for key in row:
            width = base_key_w

            if key == "SPACE":
                width = base_key_w * 4
            elif key in ("SHIFT", "ENTER"):
                width = base_key_w * 2
            elif key == "BACK":
                width = int(base_key_w * 1.6)

            y1 = start_y + row_index * (key_h + gap)
            rect = (x, y1, x + width, y1 + key_h)

            key_rects.append((rect, key))

            is_hovered = key == current_hover
            fill = "#00ffff" if is_hovered else "#333333"
            text_color = "black" if is_hovered else "white"

            canvas.create_rectangle(*rect, fill=fill, outline="white")
            label = "⌫" if key == "BACK" else key

            canvas.create_text(
                (rect[0] + rect[2]) // 2,
                (rect[1] + rect[3]) // 2,
                text=label,
                fill=text_color,
                font=("Arial", 11)
            )

            x += width + gap


def detect_keyboard_hover(x, y):
    global hover_key

    found_key = None

    for rect, key in key_rects:
        if rect[0] < x < rect[2] and rect[1] < y < rect[3]:
            found_key = key
            break

    with state_lock:
        hover_key = found_key


def draw_ink():
    with state_lock:
        active = drawing_mode
        points = list(draw_points)
        color = draw_color

    if not active:
        return

    for i in range(1, len(points)):
        canvas.create_line(
            points[i - 1][0], points[i - 1][1],
            points[i][0], points[i][1],
            fill=color, width=3, smooth=True
        )


# ============================================================
# 14. UI UPDATE - TKINTER THREAD ONLY
# ============================================================

def update_overlay():
    canvas.delete("all")

    with state_lock:
        x = cursor_x
        y = cursor_y
        visible_hands = show_hands
        hand_data = list(landmarks_store)

    if visible_hands:
        for hand in hand_data:
            for px, py in hand:
                canvas.create_oval(
                    px - 3, py - 3, px + 3, py + 3,
                    fill="white", outline=""
                )

    draw_icons()
    draw_keyboard()
    detect_keyboard_hover(x, y)
    draw_ink()
    draw_cursor(x, y)

    if not stop_event.is_set():
        root.after(16, update_overlay)  # About 60 UI refreshes per second.


# ============================================================
# 15. CAMERA / GESTURE TRACKING THREAD
# ============================================================

def tracking():
    global cursor_x, cursor_y, landmarks_store, draw_points
    global tap_state, prev_scroll_y

    try:
        while not stop_event.is_set():
            ret, frame = cap.read()

            if not ret:
                time.sleep(0.01)
                continue

            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            rgb.flags.writeable = False

            results = hands.process(rgb)

            if not results.multi_hand_landmarks:
                with state_lock:
                    landmarks_store = []

                reset_air_tap()
                handle_scroll(None, False)
                release_drag()
                smooth.reset()
                time.sleep(0.005)
                continue

            hand = results.multi_hand_landmarks[0]
            lm = hand.landmark

            # Hand landmark points are copied for the optional overlay display.
            points = [
                (int(p.x * SCREEN_W), int(p.y * SCREEN_H))
                for p in lm
            ]

            with state_lock:
                landmarks_store = [points]
                is_drawing = drawing_mode
                keyboard_active = keyboard_visible

            # Index fingertip controls the pointer.
            index = lm[8]
            cx = (index.x - FRAME_MARGIN) / (1 - 2 * FRAME_MARGIN)
            cy = (index.y - FRAME_MARGIN) / (1 - 2 * FRAME_MARGIN)

            cx = max(0.0, min(1.0, cx))
            cy = max(0.0, min(1.0, cy))

            sx, sy = smooth.run(cx, cy)
            new_x = int(sx * (SCREEN_W - 1))
            new_y = int(sy * (SCREEN_H - 1))

            with state_lock:
                cursor_x = new_x
                cursor_y = new_y

            # Move the system pointer.
            try:
                pyautogui.moveTo(new_x, new_y, _pause=False)
            except pyautogui.FailSafeException:
                pass

            # Gesture priority: scroll > pinch drag > Air Tap.
            scroll_active = is_two_finger_scroll_pose(lm)

            if scroll_active:
                handle_scroll(index, True)
                reset_air_tap()
                release_drag()

            else:
                handle_scroll(index, False)

                pinch_active = pinch_distance(lm) < PINCH_RELEASE_DISTANCE

                if pinch_active:
                    handle_drag(lm)
                    reset_air_tap()
                else:
                    release_drag()

                    # Air Tap is allowed with keyboard visible so it can type.
                    index_up = lm[8].y < lm[6].y
                    if index_up:
                        detect_air_tap(index.z)
                    else:
                        reset_air_tap()

            # Drawing mode: move index finger to draw on the overlay.
            if is_drawing:
                with state_lock:
                    if (
                        not draw_points
                        or abs(draw_points[-1][0] - new_x) > 2
                        or abs(draw_points[-1][1] - new_y) > 2
                    ):
                        draw_points.append((new_x, new_y))

                        if len(draw_points) > MAX_DRAW_POINTS:
                            del draw_points[:1000]

            detect_color_change(lm)
            time.sleep(0.001)

    except Exception as exc:
        print("AIR OS tracking error:", repr(exc))
        stop_event.set()


# ============================================================
# 16. PHYSICAL MOUSE / TOUCH CONTROLS FOR OVERLAY ICONS
# ============================================================

def on_overlay_click(event):
    global show_hands, keyboard_visible, drawing_mode

    x, y = event.x, event.y
    should_exit = False

    with state_lock:
        if hands_icon[0] < x < hands_icon[2] and hands_icon[1] < y < hands_icon[3]:
            show_hands = not show_hands

        elif keyboard_icon[0] < x < keyboard_icon[2] and keyboard_icon[1] < y < keyboard_icon[3]:
            keyboard_visible = not keyboard_visible

        elif draw_icon[0] < x < draw_icon[2] and draw_icon[1] < y < draw_icon[3]:
            drawing_mode = not drawing_mode
            if not drawing_mode:
                draw_points.clear()

        elif exit_icon[0] < x < exit_icon[2] and exit_icon[1] < y < exit_icon[3]:
            should_exit = True

    if should_exit:
        shutdown()


# ============================================================
# 17. SAFE SHUTDOWN
# ============================================================

def shutdown():
    if stop_event.is_set():
        # Continue cleanup even if the tracking thread already requested stop.
        pass

    stop_event.set()
    release_drag()

    try:
        cap.release()
    except Exception:
        pass

    try:
        hands.close()
    except Exception:
        pass

    try:
        root.destroy()
    except tk.TclError:
        pass


# ============================================================
# 18. START AIR OS
# ============================================================

canvas.bind("<Button-1>", on_overlay_click)
root.protocol("WM_DELETE_WINDOW", shutdown)

tracking_thread = threading.Thread(
    target=tracking,
    name="AirOS-Tracking",
    daemon=True
)
tracking_thread.start()

print("AIR OS started.")
print("Test scroll: index + middle up, ring down; move hand vertically.")
print("Test drag: pinch thumb + index to hold, open to release.")
print("Test Air Tap: index up, push toward camera, then release.")
print("Use the EXIT icon or close the overlay to stop.")

update_overlay()
root.mainloop()
