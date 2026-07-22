from pynput.mouse import Controller as MouseController
from pynput.mouse import Listener as MouseListener, Button
from pynput.keyboard import Listener as KeyboardListener, Key
import time
import numpy as np
from mss import mss

mouse = MouseController()
stop_flag = False
aim_enabled = False
mode = 1

SLEEP_TIME = 0.0001
AUTO_DIFF_THRESHOLD = 14
AUTO_MIN_MOVEMENT_PIXELS = 80
ROI_RADIUS = 260
prev_frame = None
last_target = None
smoothed_target = None
training_clicks = []
color_samples = []
learned_color = None
current_frame = None
current_monitor = None
COLOR_MATCH_CHANNEL_TOLERANCE = 18
COLOR_MATCH_DISTANCE_TOLERANCE = 34


def color_matches(target_color, sample_color):
    target = np.asarray(target_color, dtype=np.float32)
    sample = np.asarray(sample_color, dtype=np.float32)
    diff = np.abs(sample - target)
    channel_ok = np.all(diff <= COLOR_MATCH_CHANNEL_TOLERANCE)
    distance_ok = np.sqrt(np.sum(diff * diff)) <= COLOR_MATCH_DISTANCE_TOLERANCE
    return bool(channel_ok and distance_ok)


def on_press(key):
    global stop_flag, aim_enabled, mode
    if key == Key.esc:
        stop_flag = True
        return False
    if key == Key.f8:
        aim_enabled = not aim_enabled
        print("Aim assist enabled." if aim_enabled else "Aim assist disabled.")


def on_click(x, y, button, pressed):
    global last_target, current_frame, current_monitor, training_clicks, color_samples, learned_color, aim_enabled
    if mode != 2 or not pressed:
        return
    if button != Button.left:
        return
    if current_frame is None or current_monitor is None:
        return

    rel_x = x - current_monitor["left"]
    rel_y = y - current_monitor["top"]
    height, width = current_frame.shape[:2]
    if rel_x < 0 or rel_y < 0 or rel_x >= width or rel_y >= height:
        print("Click was outside the captured screen region. Ignored.")
        return

    click_color = current_frame[int(rel_y), int(rel_x)].astype(np.float32)
    training_clicks.append((int(rel_x), int(rel_y)))
    color_samples.append(click_color)
    if len(color_samples) < 3:
        print(f"Training click {len(color_samples)} of 3 recorded.")
        return

    learned_color = np.clip(np.mean(color_samples, axis=0), 0, 255).astype(np.uint8)
    last_target = (int(training_clicks[-1][0]), int(training_clicks[-1][1]))
    training_clicks = []
    color_samples = []
    aim_enabled = True
    print("Three training clicks recorded. Aim assist is now on and tracking the remembered color.")


def move_toward_target(target_x, target_y):
    global smoothed_target
    current_x, current_y = mouse.position
    dx = target_x - current_x
    dy = target_y - current_y

    if abs(dx) <= 1 and abs(dy) <= 1:
        return

    distance = max(abs(dx), abs(dy), 1)
    if distance > 700:
        speed = 70
    elif distance > 300:
        speed = 55
    elif distance > 120:
        speed = 40
    else:
        speed = 24

    step_x = int(dx / distance * speed)
    step_y = int(dy / distance * speed)
    mouse.position = (current_x + step_x, current_y + step_y)


def smooth_target(new_target):
    global smoothed_target
    if new_target is None:
        return smoothed_target
    if smoothed_target is None:
        smoothed_target = new_target
    else:
        alpha = 0.72
        smoothed_target = (
            int(smoothed_target[0] + alpha * (new_target[0] - smoothed_target[0])),
            int(smoothed_target[1] + alpha * (new_target[1] - smoothed_target[1])),
        )
    return smoothed_target


def find_motion_target(frame, roi_center=None):
    global prev_frame, last_target

    small = frame[::2, ::2]
    if prev_frame is None:
        prev_frame = small
        return roi_center or last_target

    height, width = small.shape[:2]
    if roi_center is None:
        x0, y0, x1, y1 = 0, 0, width, height
    else:
        cx, cy = roi_center
        cx = max(0, min(width * 2, cx)) // 2
        cy = max(0, min(height * 2, cy)) // 2
        x0 = max(0, int(cx - ROI_RADIUS / 2))
        y0 = max(0, int(cy - ROI_RADIUS / 2))
        x1 = min(width, int(cx + ROI_RADIUS / 2))
        y1 = min(height, int(cy + ROI_RADIUS / 2))

    current_roi = small[y0:y1, x0:x1]
    prev_roi = prev_frame[y0:y1, x0:x1]
    diff = np.mean(np.abs(current_roi.astype(np.int16) - prev_roi.astype(np.int16)), axis=2)
    movement_mask = diff > AUTO_DIFF_THRESHOLD
    ys, xs = np.where(movement_mask)

    prev_frame = small

    if len(xs) < AUTO_MIN_MOVEMENT_PIXELS:
        return roi_center or last_target

    center_x = int(xs.mean()) + x0
    center_y = int(ys.mean()) + y0
    last_target = (center_x * 2, center_y * 2)
    return last_target


def find_color_target(frame, roi_center=None):
    global last_target

    if learned_color is None:
        return roi_center or last_target

    height, width = frame.shape[:2]
    if roi_center is None:
        roi_center = last_target or (width // 2, height // 2)

    cx, cy = roi_center
    x0 = max(0, int(cx - ROI_RADIUS))
    y0 = max(0, int(cy - ROI_RADIUS))
    x1 = min(width, int(cx + ROI_RADIUS))
    y1 = min(height, int(cy + ROI_RADIUS))

    roi = frame[y0:y1, x0:x1]
    if roi.size == 0:
        return roi_center

    target = learned_color.astype(np.float32)
    match_points = []
    for y in range(roi.shape[0]):
        for x in range(roi.shape[1]):
            if color_matches(target, roi[y, x]):
                match_points.append((y, x))
    if not match_points:
        return roi_center
    ys = np.array([item[0] for item in match_points])
    xs = np.array([item[1] for item in match_points])

    if len(xs) == 0:
        return roi_center

    center_x = int(np.mean(xs)) + x0
    center_y = int(np.mean(ys)) + y0
    last_target = (center_x, center_y)
    return last_target


def find_hitbox_target(frame, roi_center=None):
    global last_target

    height, width = frame.shape[:2]
    if roi_center is None:
        roi_center = last_target or (width // 2, height // 2)

    cx, cy = roi_center
    x0 = max(0, int(cx - ROI_RADIUS))
    y0 = max(0, int(cy - ROI_RADIUS))
    x1 = min(width, int(cx + ROI_RADIUS))
    y1 = min(height, int(cy + ROI_RADIUS))

    roi = frame[y0:y1, x0:x1]
    if roi.size == 0:
        return roi_center

    r = roi[:, :, 0].astype(np.float32)
    g = roi[:, :, 1].astype(np.float32)
    b = roi[:, :, 2].astype(np.float32)

    brightness = (r + g + b) / 3.0
    saturation = np.sqrt((r - g) ** 2 + (g - b) ** 2 + (b - r) ** 2) / np.sqrt(3.0)
    mask = (brightness > 125) & (saturation > 45)
    ys, xs = np.where(mask)

    if len(xs) == 0:
        return roi_center

    weights = brightness[ys, xs] * saturation[ys, xs]
    center_x = int(np.average(xs, weights=weights)) + x0
    center_y = int(np.average(ys, weights=weights)) + y0
    last_target = (center_x, center_y)
    return last_target


def main():
    global mode
    keyboard_listener = KeyboardListener(on_press=on_press)
    keyboard_listener.start()

    mouse_listener = MouseListener(on_click=on_click)
    mouse_listener.start()

    print("Select mode:")
    print("1 = auto-detect moving target")
    print("2 = remember the color from 3 clicks")
    print("3 = track bright hitbox-style overlays")
    mode_input = input("Enter 1, 2, or 3: ").strip()
    if mode_input not in {"1", "2", "3"}:
        mode_input = "1"
    mode = int(mode_input)

    print("Press F8 to toggle mouse movement assist on/off. Press ESC to stop.")
    if mode == 2:
        print("In color mode, click the target 3 times while the game is visible to remember its color. After the 3rd click, aim assist turns on automatically.")

    try:
        with mss() as sct:
            monitor = sct.monitors[1]
            while not stop_flag:
                frame = np.array(sct.grab(monitor))
                frame = frame[:, :, :3]
                current_frame = frame
                current_monitor = monitor

                if aim_enabled:
                    if mode == 1:
                        target = find_motion_target(frame)
                    elif mode == 2:
                        target = find_color_target(frame, roi_center=last_target)
                    else:
                        target = find_hitbox_target(frame, roi_center=last_target)

                    if target is not None:
                        target = smooth_target(target)
                        if target is not None:
                            target_x = monitor["left"] + target[0]
                            target_y = monitor["top"] + target[1]
                            move_toward_target(target_x, target_y)

                time.sleep(SLEEP_TIME)
    except KeyboardInterrupt:
        pass
    finally:
        keyboard_listener.stop()
        mouse_listener.stop()
        keyboard_listener.join()
        mouse_listener.join()


if __name__ == "__main__":
    main()
