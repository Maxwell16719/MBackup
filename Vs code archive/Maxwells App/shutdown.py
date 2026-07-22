import os
import sys
import time
import requests

# --- CONFIGURATION ---
BIN_ID = "6a4183e2f5f4af5e293e80d7"
API_KEY = "$2a$10$cQmmZEm7Yft/pu2WJe4J1OyBqzxpy.UZeZGtDzM4JzpDlHdItiIz2"
CHECK_INTERVAL = 10  # Seconds to wait between checks
# ---------------------

URL = f"https://api.jsonbin.io/v3/b/{BIN_ID}"
HEADERS = {
    "X-Master-Key": API_KEY,
    "Content-Type": "application/json"
}

print("Shutdown monitor started. Press Ctrl+C to exit.")

while True:
    try:
        # 1. Fetch the current state from JSONbin
        response = requests.get(URL, headers=HEADERS)
        if response.status_code == 200:
            data = response.json().get("record", {})
            trigger = data.get("shutdown_trigger")

            # 2. Check if the trigger is set to 1
            if trigger == 1:
                print("Trigger detected! Resetting to 0 before shutdown...")
                
                # 3. IMMEDIATELY update the bin back to 0 to prevent a loop
                reset_data = {"shutdown_trigger": 0}
                update_response = requests.put(URL, headers=HEADERS, json=reset_data)
                
                if update_response.status_code == 200:
                    print("Successfully reset trigger to 0. Shutting down system now...")
                    
                    # 4. Trigger the terminal shutdown command
                    if sys.platform == "win32":
                        os.system("shutdown /s /t 1")  # Windows
                    elif sys.platform == "darwin" or sys.platform.startswith("linux"):
                        os.system("shutdown -h now")   # Mac / Linux
                    
                    sys.exit()
                else:
                    print(f"Failed to reset trigger: {update_response.text}. Aborting shutdown for safety.")
            
        else:
            print(f"Error fetching from JSONbin: {response.status_code}")

    except Exception as e:
        print(f"An error occurred: {e}")

    # Wait before checking again so you don't hit JSONbin API rate limits
    time.sleep(CHECK_INTERVAL)