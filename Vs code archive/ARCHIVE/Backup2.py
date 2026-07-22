# ============================
# CHUNK 1 — STARTUP SYSTEM
# ============================

import threading
import queue
import sys
import subprocess

voice_recognition_enabled = False
spoken_responses_enabled = False

tts_task_queue = queue.Queue()
shutdown_event = threading.Event()

def ask_yes_no(prompt: str) -> bool:
    """Ask a yes/no question until valid input is given."""
    while True:
        answer = input(prompt).strip().lower()
        if answer in ("yes", "y"):
            return True
        if answer in ("no", "n"):
            return False
        print("Please answer 'yes' or 'no'.")

def print_startup_instructions(voice_mode: bool):
    print()
    if voice_mode:
        print("Assistant running. Say or type 'hey python' to wake me up.")
    else:
        print("Assistant running in typed-only mode. Type your commands directly.")

    print("Type 'End' anytime to stop the program.")
    print()
    print("Examples:")

    examples = [
        "open chrome",
        "open notepad",
        "open calculator",
        "open file explorer",
        "open paint",
        "open camera",
        "open settings",
        "open command prompt",
        "open powershell",
        "open vscode",
        "what is 5+5",
        "take a screenshot",
        "type hello"
    ]

    if voice_mode:
        print("  hey python")
        for ex in examples:
            print(" ", ex)
    else:
        for ex in examples:
            print(" ", ex)
        print("  End")
    print()

def startup_sequence():
    global voice_recognition_enabled, spoken_responses_enabled

    print("Welcome to your Python assistant.")
    print()

    voice_recognition_enabled = ask_yes_no("Enable voice recognition? (yes/no): ")
    spoken_responses_enabled = ask_yes_no("Enable spoken responses? (yes/no): ")

    print()
    print("Voice recognition enabled." if voice_recognition_enabled else "Voice recognition disabled.")
    print("Spoken responses enabled." if spoken_responses_enabled else "Spoken responses disabled.")
    print()

    print_startup_instructions(voice_mode=voice_recognition_enabled)

# ============================
# CHUNK 2 — COMMAND PARSER
# ============================

import re
import webbrowser
import pyautogui

def is_medical_question(text: str) -> bool:
    medical_keywords = [
        "injury", "hurt", "pain", "jammed", "sprain", "burn",
        "cut", "bleeding", "dizzy", "sick", "medicine", "treat",
        "treatment", "heal", "healing", "bandage", "first aid"
    ]
    text_lower = text.lower()
    return any(word in text_lower for word in medical_keywords)

def handle_google_search(query: str):
    """Does NOT open Chrome. Only acknowledges."""
    if spoken_responses_enabled:
        enqueue_tts(f"You asked about {query}.")
    safe_print(f"You asked about: {query}")

def evaluate_math(expr: str):
    try:
        result = eval(expr, {"__builtins__": {}}, {})
        return str(result)
    except Exception:
        return None

# Common Windows apps (generic commands)
known_apps = {
    "notepad": "notepad",
    "calculator": "calc",
    "file explorer": "explorer",
    "paint": "mspaint",
    "camera": "microsoft.windows.camera:",
    "settings": "ms-settings:",
    "command prompt": "cmd",
    "powershell": "powershell",
    "vscode": "code",
    "chrome": "chrome"
}

def open_app(app_name: str):
    app = known_apps.get(app_name)
    if not app:
        safe_print(f"Unknown app: {app_name}")
        return

    try:
        subprocess.Popen(app, shell=True)
        if spoken_responses_enabled:
            enqueue_tts(f"Opening {app_name}.")
        safe_print(f"Opening {app_name}")
    except Exception:
        safe_print(f"Failed to open {app_name}")

def parse_command(text: str):
    cleaned = text.strip().lower()

    # END
    if cleaned == "end":
        shutdown_event.set()
        if spoken_responses_enabled:
            enqueue_tts("Shutting down. Goodbye, Helena.")
        safe_print("Shutting down...")
        return

    # GREETINGS
    if cleaned in ("hi", "hello", "hey", "yo", "sup", "good morning", "good evening"):
        if spoken_responses_enabled:
            enqueue_tts("Hello Helena.")
        safe_print("Hello Helena.")
        return

    # MEDICAL → safe redirect
    if is_medical_question(cleaned):
        handle_google_search(text)
        return

    # OPEN APP
    if cleaned.startswith("open "):
        target = cleaned[5:].strip()
        open_app(target)
        return

    # SEARCH (no Chrome)
    if cleaned.startswith("search for "):
        query = cleaned[len("search for "):].strip()
        handle_google_search(query)
        return

    # MATH
    if cleaned.startswith("what is "):
        expr = cleaned[8:].strip()
        result = evaluate_math(expr)
        if result is not None:
            if spoken_responses_enabled:
                enqueue_tts(f"The answer is {result}.")
            safe_print(f"The answer is {result}")
            return
        handle_google_search(text)
        return

    # TYPE
    if cleaned.startswith("type "):
        to_type = text[5:]
        pyautogui.write(to_type)
        if spoken_responses_enabled:
            enqueue_tts(f"Typing {to_type}.")
        safe_print(f"Typing '{to_type}'")
        return

    # SCREENSHOT
    if cleaned == "take a screenshot":
        screenshot = pyautogui.screenshot()
        screenshot.save("screenshot.png")
        if spoken_responses_enabled:
            enqueue_tts("Screenshot taken.")
        safe_print("Screenshot saved.")
        return

    # UNKNOWN → do nothing (NO Chrome)
    safe_print("I didn't understand that.")

# ============================
# CHUNK 3 — OUTPUT SYSTEM
# ============================

import time
import asyncio
import edge_tts
import pyttsx3
from playsound import playsound

print_lock = threading.Lock()
file_lock = threading.Lock()

fallback_engine = pyttsx3.init()

def safe_print(text: str):
    with print_lock:
        print(text)

def typewriter_print(text: str, delay: float = 0.015):
    with print_lock:
        for char in text:
            print(char, end="", flush=True)
            time.sleep(delay)
        print()

async def speak_edge_tts(text: str):
    try:
        communicate = edge_tts.Communicate(text, "en-US-AriaNeural")
        with file_lock:
            await communicate.save("voice.mp3")
        playsound("voice.mp3")
    except Exception:
        speak_fallback(text)

def speak_fallback(text: str):
    try:
        fallback_engine.say(text)
        fallback_engine.runAndWait()
    except Exception:
        pass

def enqueue_tts(text: str):
    tts_task_queue.put(text)

def tts_worker():
    while not shutdown_event.is_set():
        try:
            text = tts_task_queue.get(timeout=0.1)
        except queue.Empty:
            continue

        if not spoken_responses_enabled:
            typewriter_print(text)
            continue

        try:
            asyncio.run(speak_edge_tts(text))
        except Exception:
            speak_fallback(text)

        tts_task_queue.task_done()

tts_thread = threading.Thread(target=tts_worker, daemon=True)
tts_thread.start()

# ============================
# CHUNK 4 — INPUT SYSTEM
# ============================

import speech_recognition as sr

recognizer = sr.Recognizer()
microphone = sr.Microphone()

def process_command_and_queue(text: str):
    safe_print(f"{text}")
    parse_command(text)

def typed_input_loop():
    while not shutdown_event.is_set():
        user_input = input(">").strip()
        if not user_input:
            continue
        process_command_and_queue(user_input)

def voice_input_loop():
    safe_print("Listening for 'hey python'...")

    while not shutdown_event.is_set():
        try:
            with microphone as source:
                recognizer.adjust_for_ambient_noise(source)
                audio = recognizer.listen(source, phrase_time_limit=5)

            try:
                text = recognizer.recognize_google(audio).lower().strip()
            except Exception:
                continue

            if not text:
                continue

            if "hey python" in text:
                safe_print("Wake word detected. Listening for command...")

                with microphone as source:
                    recognizer.adjust_for_ambient_noise(source)
                    audio = recognizer.listen(source, phrase_time_limit=6)

                try:
                    command = recognizer.recognize_google(audio).strip()
                except Exception:
                    continue

                if command:
                    process_command_and_queue(command)

        except KeyboardInterrupt:
            shutdown_event.set()
            break

# ============================
# CHUNK 5 — MAIN LOOP
# ============================

def main():
    safe_print("Assistant is ready.")

    try:
        if voice_recognition_enabled:
            voice_input_loop()
        else:
            typed_input_loop()

    except KeyboardInterrupt:
        shutdown_event.set()

    finally:
        safe_print("Waiting for TTS queue to finish...")
        tts_task_queue.join()

        safe_print("Shutting down TTS thread...")
        shutdown_event.set()
        time.sleep(0.2)

        safe_print("Goodbye, Helena.")

# ============================
# CHUNK 6 — FINAL POLISH
# ============================

def normalize_text(text: str) -> str:
    return " ".join(text.strip().split()).lower()

def graceful_shutdown():
    shutdown_event.set()
    safe_print("Finishing remaining speech tasks...")
    try:
        tts_task_queue.join()
    except Exception:
        pass
    safe_print("Closing assistant...")
    time.sleep(0.2)
    safe_print("Program ended.")

def safe_execute(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except Exception as e:
        safe_print(f"An unexpected error occurred: {e}")
        return None

def future_feature_placeholder():
    pass

if __name__ == "__main__":
    startup_sequence()
    main()