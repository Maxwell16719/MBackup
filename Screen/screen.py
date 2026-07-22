import time
import base64
import requests
from PIL import Image
import io
import mss
from plyer import notification
import tkinter as tk

# ---------------------------------------------------------
# CONFIG: 6 BINS, 1 MASTER KEY
# ---------------------------------------------------------

BIN_1 = "6a4a78bbf5f4af5e2962c499"
BIN_2 = "6a4a78cbda38895dfe3134d7"
BIN_3 = "6a4a78def5f4af5e2962c50b"
BIN_4 = "6a4a78e8f5f4af5e2962c51e"
BIN_5 = "6a4a7b5ada38895dfe313c6e"
BIN_6 = "6a4a7b65da38895dfe313c86"

MASTER_KEY = "$2a$10$cQmmZEm7Yft/pu2WJe4J1OyBqzxpy.UZeZGtDzM4JzpDlHdItiIz2"

URLS = [
    f"https://api.jsonbin.io/v3/b/{BIN_1}",
    f"https://api.jsonbin.io/v3/b/{BIN_2}",
    f"https://api.jsonbin.io/v3/b/{BIN_3}",
    f"https://api.jsonbin.io/v3/b/{BIN_4}",
    f"https://api.jsonbin.io/v3/b/{BIN_5}",
    f"https://api.jsonbin.io/v3/b/{BIN_6}",
]

# ---------------------------------------------------------
# COUNTDOWN OVERLAY
# ---------------------------------------------------------

def countdown_overlay(seconds=5):
    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.configure(bg="black")
    root.attributes("-alpha", 0.6)

    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    win_w, win_h = 300, 150
    x = (screen_w - win_w) // 2
    y = (screen_h - win_h) // 2
    root.geometry(f"{win_w}x{win_h}+{x}+{y}")

    label = tk.Label(root, text="", font=("Arial", 48), fg="white", bg="black")
    label.pack(expand=True)

    def update(n):
        if n == 0:
            root.destroy()
            return
        label.config(text=str(n))
        root.after(1000, update, n - 1)

    update(seconds)
    root.mainloop()

# ---------------------------------------------------------
# UNIVERSAL SCREEN CAPTURE
# ---------------------------------------------------------

def universal_capture():
    with mss.mss() as sct:
        monitor = sct.monitors[1]  # primary monitor
        screenshot = sct.grab(monitor)
        img = Image.frombytes("RGB", (screenshot.width, screenshot.height), screenshot.rgb)
        return img

# ---------------------------------------------------------
# HELPERS
# ---------------------------------------------------------

def img_to_base64(img):
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=85, optimize=True)
    return base64.b64encode(buffer.getvalue()).decode()

def base64_to_img(b64):
    return Image.open(io.BytesIO(base64.b64decode(b64)))

def upload_part(url, data, index):
    headers = {"Content-Type": "application/json", "X-Master-Key": MASTER_KEY}
    r = requests.put(url, json={"data": data}, headers=headers)
    if r.status_code != 200:
        print(f"BIN {index+1} upload failed: {r.status_code} {r.text}")

def download_part(url, index):
    headers = {"X-Master-Key": MASTER_KEY}
    r = requests.get(url, headers=headers)
    if r.status_code != 200:
        print(f"BIN {index+1} download failed: {r.status_code} {r.text}")
        return None
    try:
        return r.json()["record"]["data"]
    except:
        print(f"BIN {index+1} has invalid or empty data.")
        return None

def clear_part(url, index):
    headers = {"Content-Type": "application/json", "X-Master-Key": MASTER_KEY}
    requests.put(url, json={"data": None}, headers=headers)

# ---------------------------------------------------------
# GUI CODE PROMPT
# ---------------------------------------------------------

def ask_code():
    root = tk.Tk()
    root.title("Enter Receive Code")
    root.geometry("300x150")
    root.resizable(False, False)

    label = tk.Label(root, text="Enter receive code:", font=("Arial", 12))
    label.pack(pady=10)

    entry = tk.Entry(root, font=("Arial", 12), show="*")
    entry.pack(pady=5)

    result = {"code": None}

    def submit():
        result["code"] = entry.get()
        root.destroy()

    btn = tk.Button(root, text="Submit", command=submit)
    btn.pack(pady=10)

    root.mainloop()
    return result["code"]

# ---------------------------------------------------------
# SEND MODE
# ---------------------------------------------------------

def send_mode():
    countdown_overlay(5)

    screenshot = universal_capture()
    width, height = screenshot.size

    if height > width:
        screenshot = screenshot.rotate(90, expand=True)
        width, height = screenshot.size

    TARGET_WIDTH = 900
    aspect = height / width
    TARGET_HEIGHT = int(TARGET_WIDTH * aspect)
    screenshot = screenshot.resize((TARGET_WIDTH, TARGET_HEIGHT), Image.LANCZOS)

    width, height = screenshot.size
    slice_width = width // 6
    parts = []

    for i in range(6):
        left = i * slice_width
        right = left + slice_width
        crop = screenshot.crop((left, 0, right, height))
        parts.append(img_to_base64(crop))

    for i, url in enumerate(URLS):
        upload_part(url, parts[i], i)

    notification.notify(
        title="Transfer Complete",
        message="Your screenshot slices were uploaded successfully.",
        timeout=5
    )

# ---------------------------------------------------------
# RECEIVE MODE
# ---------------------------------------------------------

def receive_mode():
    code = ask_code()
    if code != "1234":
        print("Wrong code.")
        return

    parts = [download_part(url, i) for i, url in enumerate(URLS)]
    if not all(parts):
        print("One or more bins are empty. Cannot reassemble.")
        return

    imgs = [base64_to_img(p) for p in parts]
    slice_width, height = imgs[0].size
    final_img = Image.new("RGB", (slice_width * 6, height))

    for i, img in enumerate(imgs):
        final_img.paste(img, (i * slice_width, 0))

    final_img.show()

    time.sleep(10)
    for i, url in enumerate(URLS):
        clear_part(url, i)

# ---------------------------------------------------------
# GUI MENU
# ---------------------------------------------------------

def gui_menu():
    root = tk.Tk()
    root.title("Screen Transfer")
    root.geometry("320x200")
    root.resizable(False, False)

    label = tk.Label(root, text="Choose Mode", font=("Arial", 16))
    label.pack(pady=20)

    def send():
        root.destroy()
        send_mode()

    def receive():
        root.destroy()
        receive_mode()

    btn1 = tk.Button(root, text="Send (capture & upload)", font=("Arial", 12), command=send)
    btn1.pack(pady=10)

    btn2 = tk.Button(root, text="Receive (download & reassemble)", font=("Arial", 12), command=receive)
    btn2.pack(pady=10)

    root.mainloop()

# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main():
    gui_menu()

if __name__ == "__main__":
    main()
