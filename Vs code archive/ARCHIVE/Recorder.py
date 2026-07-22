import cv2
import mss
import numpy as np
import time
import os
import threading
import win32con
import win32gui
import win32api

# ---------------- CONFIG ----------------
OUTPUT_DIR = r"C:\ScreenRecordings"
FPS = 15
STOP_COMMAND = "stop"
# ----------------------------------------

stop_recording = False

# Shutdown handler
def wndproc(hwnd, msg, wparam, lparam):
    global stop_recording
    if msg == win32con.WM_QUERYENDSESSION:
        stop_recording = True
        return 1
    return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)

def create_message_window():
    wc = win32gui.WNDCLASS()
    hinst = wc.hInstance = win32api.GetModuleHandle(None)
    wc.lpszClassName = "ShutdownListener"
    wc.lpfnWndProc = wndproc
    class_atom = win32gui.RegisterClass(wc)
    hwnd = win32gui.CreateWindow(
        class_atom, "ShutdownListener",
        0, 0, 0, 0, 0,
        0, 0, hinst, None
    )
    return hwnd

# Thread that waits for user command
def command_listener():
    global stop_recording
    while not stop_recording:
        cmd = input("").strip().lower()
        if cmd == STOP_COMMAND:
            print("Stop command received.")
            stop_recording = True
            break

def main():
    global stop_recording

    # Ensure output folder exists
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    hwnd = create_message_window()

    # Start command listener thread
    threading.Thread(target=command_listener, daemon=True).start()

    with mss.MSS() as sct:
        monitor = sct.monitors[1]
        width, height = monitor["width"], monitor["height"]

        timestamp = time.strftime("%Y-%m-%d_%H-%M-%S")
        out_path = os.path.join(OUTPUT_DIR, f"recording_{timestamp}.mp4")

        fourcc = cv2.VideoWriter_fourcc(*"XVID")
        out = cv2.VideoWriter(out_path, fourcc, FPS, (width, height))

        if not out.isOpened():
            print("ERROR: Could not open video writer.")
            return

        print(f"Recording started. Saving to:\n{out_path}")
        print(f"Type '{STOP_COMMAND}' to stop recording.")

        frame_interval = 1.0 / FPS
        last_time = time.time()

        while not stop_recording:
            while win32gui.PumpWaitingMessages():
                pass

            now = time.time()
            if now - last_time < frame_interval:
                time.sleep(0.001)
                continue
            last_time = now

            img = sct.grab(monitor)
            frame = cv2.cvtColor(np.array(img), cv2.COLOR_BGRA2BGR)
            out.write(frame)

        print("Stopping and saving...")
        out.release()
        cv2.destroyAllWindows()
        print("Saved:", out_path)

if __name__ == "__main__":
    main()
