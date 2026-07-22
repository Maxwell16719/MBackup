import time
import cv2
import mss
import numpy as np
import os
import signal
import atexit
import win32api
import win32con

FPS = 20
SEGMENT_SECONDS = 120  # 2 minutes
MAIN_FILE = "main_recording.mp4"
SEGMENT_DIR = "segments"

main_out = None
segment_out = None
segment_start_time = None
segment_index = 0

def safe_close():
    global main_out, segment_out
    try:
        if main_out is not None:
            main_out.release()
            print("[INFO] Main recording saved.")
    except Exception as e:
        print(f"[ERROR] Failed to close main recording: {e}")

    try:
        if segment_out is not None:
            segment_out.release()
            print("[INFO] Segment saved.")
    except Exception as e:
        print(f"[ERROR] Failed to close segment: {e}")

def handle_exit(sig):
    print(f"[INFO] Exit event ({sig}). Saving files...")
    safe_close()
    os._exit(0)

# Catch console close, shutdown, logoff
win32api.SetConsoleCtrlHandler(
    lambda event: (
        handle_exit(event)
        if event in (
            win32con.CTRL_CLOSE_EVENT,
            win32con.CTRL_LOGOFF_EVENT,
            win32con.CTRL_SHUTDOWN_EVENT
        ) else False
    ),
    True
)

# Ctrl+C
signal.signal(signal.SIGINT, lambda s, f: handle_exit("SIGINT"))

# Fallback
atexit.register(safe_close)

def start_new_segment(width, height):
    global segment_out, segment_start_time, segment_index

    # Close previous segment
    if segment_out is not None:
        segment_out.release()

    start_min = segment_index * (SEGMENT_SECONDS // 60)
    end_min = start_min + (SEGMENT_SECONDS // 60)

    filename = f"segment_{start_min}_{end_min}.mp4"
    filepath = os.path.join(SEGMENT_DIR, filename)

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    segment_out = cv2.VideoWriter(filepath, fourcc, FPS, (width, height))

    segment_start_time = time.time()
    segment_index += 1

    print(f"[INFO] Started new segment: {filename}")

def main():
    global main_out, segment_out, segment_start_time

    if not os.path.exists(SEGMENT_DIR):
        os.makedirs(SEGMENT_DIR)

    with mss.mss() as sct:
        monitor = sct.monitors[1]
        width = monitor["width"]
        height = monitor["height"]

        print("[INFO] Starting main + segmented recording...")
        print("[INFO] Will resume automatically after wake.")
        print("[INFO] Close window or press Ctrl+C to stop.")

        # MAIN recording
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        main_out = cv2.VideoWriter(MAIN_FILE, fourcc, FPS, (width, height))

        # FIRST segment
        start_new_segment(width, height)

        last_frame_time = time.time()
        frame_interval = 1.0 / FPS

        try:
            while True:
                now = time.time()

                # Detect sleep/wake
                if now - last_frame_time > 5:
                    print("[INFO] System woke from sleep. Resuming recording...")

                last_frame_time = now

                # Check if segment time is up
                if now - segment_start_time >= SEGMENT_SECONDS:
                    start_new_segment(width, height)

                frame_start = time.time()

                img = sct.grab(monitor)
                frame = np.array(img)
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

                # Write to main file
                main_out.write(frame)

                # Write to segment file
                segment_out.write(frame)

                frame_time = time.time() - frame_start
                sleep_time = frame_interval - frame_time
                if sleep_time > 0:
                    time.sleep(sleep_time)

        except KeyboardInterrupt:
            print("[INFO] Stopped manually.")

        except Exception as e:
            print(f"[ERROR] {e}")
            print("[INFO] Partial files saved.")

        finally:
            safe_close()

if __name__ == "__main__":
    main()
