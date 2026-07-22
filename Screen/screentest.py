import time
import base64
import requests
from PIL import ImageGrab, Image
import io

# ---------------------------------------------------------
# PUT YOUR 4 BIN IDS HERE (ONE MASTER KEY)
# ---------------------------------------------------------

BIN_1 = "6a4a78bbf5f4af5e2962c499"
BIN_2 = "6a4a78cbda38895dfe3134d7"
BIN_3 = "6a4a78def5f4af5e2962c50b"
BIN_4 = "6a4a78e8f5f4af5e2962c51e"

MASTER_KEY = "$2a$10$cQmmZEm7Yft/pu2WJe4J1OyBqzxpy.UZeZGtDzM4JzpDlHdItiIz2"

URLS = [
    f"https://api.jsonbin.io/v3/b/{BIN_1}",
    f"https://api.jsonbin.io/v3/b/{BIN_2}",
    f"https://api.jsonbin.io/v3/b/{BIN_3}",
    f"https://api.jsonbin.io/v3/b/{BIN_4}"
]


# ---------------------------------------------------------
# Helper functions
# ---------------------------------------------------------

def img_to_base64(img):
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode()


def base64_to_img(b64):
    data = base64.b64decode(b64)
    return Image.open(io.BytesIO(data))


def upload_part(url, data, index):
    headers = {
        "Content-Type": "application/json",
        "X-Master-Key": MASTER_KEY
    }

    print(f"\nUploading slice {index+1} to BIN {index+1}...")
    print(f"Slice {index+1} Base64 length: {len(data)} bytes")

    r = requests.put(url, json={"data": data}, headers=headers)

    print(f"Upload status code BIN {index+1}: {r.status_code}")
    try:
        print(f"Upload response BIN {index+1}: {r.json()}")
    except:
        print(f"Upload response BIN {index+1}: (non-JSON response)")


def download_part(url, index):
    headers = {"X-Master-Key": MASTER_KEY}

    print(f"\nDownloading slice {index+1} from BIN {index+1}...")
    r = requests.get(url, headers=headers)

    print(f"Download status code BIN {index+1}: {r.status_code}")
    try:
        data = r.json()["record"]["data"]
        print(f"BIN {index+1} contains: {('EMPTY' if data is None else 'DATA PRESENT')}")
        return data
    except Exception as e:
        print(f"Error reading BIN {index+1}: {e}")
        return None


def clear_part(url, index):
    headers = {
        "Content-Type": "application/json",
        "X-Master-Key": MASTER_KEY
    }
    print(f"Clearing BIN {index+1}...")
    r = requests.put(url, json={"data": None}, headers=headers)
    print(f"Clear status BIN {index+1}: {r.status_code}")


# ---------------------------------------------------------
# SEND MODE (DIAGNOSTIC)
# ---------------------------------------------------------

def send_mode():
    print("Capturing screen...")

    screenshot = ImageGrab.grab()
    width, height = screenshot.size

    # Force landscape
    if height > width:
        screenshot = screenshot.rotate(90, expand=True)
        width, height = screenshot.size
        print("Rotated screenshot to landscape mode.")

    # Resize to smaller landscape snapshot
    TARGET_WIDTH = 800
    aspect = height / width
    TARGET_HEIGHT = int(TARGET_WIDTH * aspect)

    screenshot = screenshot.resize((TARGET_WIDTH, TARGET_HEIGHT), Image.LANCZOS)
    width, height = screenshot.size

    print(f"Resized snapshot: {width}x{height}")

    # Split into 4 slices
    slice_width = width // 4
    parts = []

    print("\n--- SLICE DIAGNOSTICS ---")
    for i in range(4):
        left = i * slice_width
        right = left + slice_width
        crop = screenshot.crop((left, 0, right, height))

        print(f"Slice {i+1}: {crop.size}")
        b64 = img_to_base64(crop)
        parts.append(b64)

    print("\n--- UPLOAD DIAGNOSTICS ---")
    for i, url in enumerate(URLS):
        upload_part(url, parts[i], i)

    print("\nAll slices uploaded (diagnostic mode).")


# ---------------------------------------------------------
# RECEIVE MODE (DIAGNOSTIC)
# ---------------------------------------------------------

def receive_mode():
    code = input("Enter receive code: ")

    if code != "1234":
        print("Wrong code.")
        return

    print("\n--- DOWNLOAD DIAGNOSTICS ---")
    parts = []
    for i, url in enumerate(URLS):
        data = download_part(url, i)
        parts.append(data)

    if not all(parts):
        print("\n❌ One or more bins are empty. Cannot reassemble.")
        return

    print("\nAll bins contain data. Reassembling image...")

    imgs = [base64_to_img(p) for p in parts]

    slice_width, height = imgs[0].size
    total_width = slice_width * 4

    final_img = Image.new("RGB", (total_width, height))

    for i, img in enumerate(imgs):
        final_img.paste(img, (i * slice_width, 0))

    final_img.show()

    print("\nImage shown. Clearing bins in 10 seconds...")
    time.sleep(10)

    print("\n--- CLEAR DIAGNOSTICS ---")
    for i, url in enumerate(URLS):
        clear_part(url, i)

    print("\nAll bins cleared.")


# ---------------------------------------------------------
# MAIN MENU
# ---------------------------------------------------------

def main():
    print("1 = Send (diagnostic capture & upload)")
    print("2 = Receive (diagnostic download & reassemble)")

    mode = input("Mode: ")

    if mode == "1":
        send_mode()
    elif mode == "2":
        receive_mode()
    else:
        print("Invalid mode.")


if __name__ == "__main__":
    main()
