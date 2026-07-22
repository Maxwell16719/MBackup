import threading
import queue
import sys

# ============================
# CONFIG & GLOBAL STATE
# ============================

voice_recognition_enabled = False
spoken_responses_enabled = False

# These will be used later when we add TTS + queue
tts_task_queue = queue.Queue()
shutdown_event = threading.Event()


def ask_yes_no(prompt: str) -> bool:
    """
    Ask a yes/no question in the console and return True for yes, False for no.
    Keeps asking until a valid answer is given.
    """
    while True:
        answer = input(prompt).strip().lower()
        if answer in ("yes", "y"):
            return True
        if answer in ("no", "n"):
            return False
        print("Please answer 'yes' or 'no'.")


def print_startup_instructions(voice_mode: bool):
    """
    Print startup instructions and example commands depending on mode.
    voice_mode = True  -> requires 'hey python'
    voice_mode = False -> direct commands, no wake word
    """
    print()
    if voice_mode:
        print("Assistant running. Say or type 'hey python' to wake me up.")
    else:
        print("Assistant running in typed-only mode. Type your commands directly.")

    print("Type 'End' anytime to stop the program.")
    print()
    print("Examples:")
    if voice_mode:
        print("  hey python")
        print("  what is 5+5")
        print("  open chrome")
        print("  search for cats")
        print("  take a screenshot")
        print("  type hello")
    else:
        print("  open chrome")
        print("  what is 5+5")
        print("  search for cats")
        print("  take a screenshot")
        print("  type hello")
        print("  End")
    print()


def startup_sequence():
    """
    Run at the very beginning of the program.
    Asks:
      - Enable voice recognition? (yes/no)
      - Enable spoken responses? (yes/no)
    Sets global flags accordingly and prints instructions.
    """
    global voice_recognition_enabled, spoken_responses_enabled

    print("Welcome to your Python assistant.")
    print()

    # 1) Voice recognition toggle
    voice_recognition_enabled = ask_yes_no("Enable voice recognition? (yes/no): ")

    # 2) Spoken responses toggle
    spoken_responses_enabled = ask_yes_no("Enable spoken responses? (yes/no): ")

    # Print mode summary
    print()
    if voice_recognition_enabled:
        print("Voice recognition enabled.")
    else:
        print("Voice recognition disabled. Typed-only mode.")

    if spoken_responses_enabled:
        print("Spoken responses enabled.")
    else:
        print("Spoken responses disabled. Text-only responses.")
    print()

    # Print startup instructions based on mode
    print_startup_instructions(voice_mode=voice_recognition_enabled)


# Call this at the very top of your main flow (before loops)
if __name__ == "__main__":
    startup_sequence()
    # After this, we will later add:
    # - input loops
    # - command parsing
    # - TTS queue usage
    # For now, this just sets up the mode and prints instructions.
    # We'll extend from here in the next chunks.

# ============================
# SECTION 1B — COMMAND PARSER
# ============================

import re
import webbrowser
import pywhatkit
import pyautogui

# This function will be defined in Section 2 later.
# For now, we assume it exists:
#   enqueue_tts(text)
#   safe_print(text)
#   spoken_responses_enabled (global)


def is_medical_question(text: str) -> bool:
    """
    Detect if the user is asking for medical advice.
    We do NOT answer medical questions.
    """
    medical_keywords = [
        "injury", "hurt", "pain", "jammed", "sprain", "burn",
        "cut", "bleeding", "dizzy", "sick", "medicine", "treat",
        "treatment", "heal", "healing", "bandage", "first aid"
    ]
    text_lower = text.lower()
    return any(word in text_lower for word in medical_keywords)


def handle_google_search(query: str):
    """
    Your chosen behavior:
    Spoken:  “I’ll search Google for that, Helena.”
    Printed: “query — Queue position: X”
    Then opens Google.
    """
    # Speak acknowledgment (if enabled)
    if spoken_responses_enabled:
        enqueue_tts("I'll search Google for that, Helena.")

    # Print queue position (handled by enqueue_tts)
    safe_print(f"{query} — Queue position: {tts_task_queue.qsize() + 1}")

    # Open Google search
    try:
        pywhatkit.search(query)
    except Exception:
        webbrowser.open(f"https://www.google.com/search?q={query}")


def evaluate_math(expr: str):
    """
    Safely evaluate simple math expressions.
    """
    try:
        result = eval(expr, {"__builtins__": {}}, {})
        return str(result)
    except Exception:
        return None


def parse_command(text: str):
    """
    Main command parser.
    Decides what the user meant and triggers the correct action.
    """

    cleaned = text.strip().lower()

    # ============================
    # END PROGRAM
    # ============================
    if cleaned == "end":
        shutdown_event.set()
        if spoken_responses_enabled:
            enqueue_tts("Shutting down. Goodbye, Helena.")
        safe_print("Shutting down...")
        return

    # ============================
    # MEDICAL QUESTIONS → GOOGLE
    # ============================
    if is_medical_question(cleaned):
        handle_google_search(text)
        return

    # ============================
    # OPEN COMMAND
    # ============================
    if cleaned.startswith("open "):
        target = text[5:].strip()
        if spoken_responses_enabled:
            enqueue_tts(f"Opening {target}.")
        safe_print(f"Opening {target} — Queue position: {tts_task_queue.qsize() + 1}")

        # Basic examples
        if target == "chrome":
            webbrowser.open("https://www.google.com")
        else:
            # Generic fallback
            webbrowser.open(f"https://www.google.com/search?q={target}")
        return

    # ============================
    # SEARCH COMMAND
    # ============================
    if cleaned.startswith("search for "):
        query = text[len("search for "):].strip()
        handle_google_search(query)
        return

    # ============================
    # MATH COMMAND
    # ============================
    if cleaned.startswith("what is "):
        expr = text[8:].strip()
        result = evaluate_math(expr)
        if result is not None:
            if spoken_responses_enabled:
                enqueue_tts(f"The answer is {result}.")
            safe_print(f"The answer is {result} — Queue position: {tts_task_queue.qsize() + 1}")
            return
        else:
            # Not math → Google search
            handle_google_search(text)
            return

    # ============================
    # TYPE COMMAND
    # ============================
    if cleaned.startswith("type "):
        to_type = text[5:]
        pyautogui.write(to_type)
        if spoken_responses_enabled:
            enqueue_tts(f"Typing {to_type}.")
        safe_print(f"Typing '{to_type}' — Queue position: {tts_task_queue.qsize() + 1}")
        return

    # ============================
    # SCREENSHOT
    # ============================
    if cleaned == "take a screenshot":
        screenshot = pyautogui.screenshot()
        screenshot.save("screenshot.png")
        if spoken_responses_enabled:
            enqueue_tts("Screenshot taken.")
        safe_print(f"Screenshot saved — Queue position: {tts_task_queue.qsize() + 1}")
        return

    # ============================
    # UNKNOWN → GOOGLE SEARCH
    # ============================
    handle_google_search(text)

# ============================
# SECTION 2 — OUTPUT SYSTEM
# ============================

import threading
import queue
import time
import asyncio
import edge_tts
import pyttsx3
from playsound import playsound

print_lock = threading.Lock()
file_lock = threading.Lock()

# Global queue already created in Chunk 1
# tts_task_queue = queue.Queue()

# Initialize pyttsx3 fallback engine
fallback_engine = pyttsx3.init()


def safe_print(text: str):
    """
    Thread-safe printing to avoid scrambled console output.
    """
    with print_lock:
        print(text)


def typewriter_print(text: str, delay: float = 0.015):
    """
    Clean typewriter-style output.
    """
    with print_lock:
        for char in text:
            print(char, end="", flush=True)
            time.sleep(delay)
        print()


async def speak_edge_tts(text: str):
    """
    Primary TTS engine: Edge-TTS.
    Saves to voice.mp3 and plays it.
    """
    try:
        communicate = edge_tts.Communicate(text, "en-US-AriaNeural")

        # Save audio
        with file_lock:
            await communicate.save("voice.mp3")

        # Play audio
        playsound("voice.mp3")

    except Exception:
        # If Edge-TTS fails, fallback to pyttsx3
        speak_fallback(text)


def speak_fallback(text: str):
    """
    Offline fallback TTS using pyttsx3.
    """
    try:
        fallback_engine.say(text)
        fallback_engine.runAndWait()
    except Exception:
        # If even fallback fails, silently ignore
        pass


def enqueue_tts(text: str):
    """
    Add text to the TTS queue.
    """
    tts_task_queue.put(text)


def tts_worker():
    """
    Worker thread that processes TTS tasks in order.
    """
    while not shutdown_event.is_set():
        try:
            text = tts_task_queue.get(timeout=0.1)
        except queue.Empty:
            continue

        # If spoken responses disabled → print only
        if not spoken_responses_enabled:
            typewriter_print(text)
            continue

        # Speak using Edge-TTS with fallback
        try:
            asyncio.run(speak_edge_tts(text))
        except Exception:
            speak_fallback(text)

        tts_task_queue.task_done()


# Start the TTS worker thread
tts_thread = threading.Thread(target=tts_worker, daemon=True)
tts_thread.start()

# ============================
# SECTION 3 — INPUT SYSTEM
# ============================

import speech_recognition as sr

recognizer = sr.Recognizer()
microphone = sr.Microphone()


def process_command_and_queue(text: str):
    """
    Sends a command to the parser and prints queue position.
    """
    # Print queue position BEFORE speaking
    safe_print(f"{text} — Queue position: {tts_task_queue.qsize() + 1}")
    parse_command(text)


def typed_input_loop():
    """
    Handles typed-only mode (voice_recognition_enabled = False).
    No wake word required.
    """
    while not shutdown_event.is_set():
        user_input = input("> ").strip()
        if not user_input:
            continue
        process_command_and_queue(user_input)


def voice_input_loop():
    """
    Handles voice mode (voice_recognition_enabled = True).
    Requires wake word: 'hey python'
    """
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

            # Wake word required
            if "hey python" in text:
                safe_print("Wake word detected. Listening for command...")

                # Listen for the actual command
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
# SECTION 4 — MAIN LOOP / GLUE
# ============================

def main():
    """
    Connects all systems:
    - Startup (already executed in Chunk 1)
    - Input mode selection
    - Runs the correct loop
    - Handles shutdown cleanly
    """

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


# Run main only if this file is executed directly
if __name__ == "__main__":
    main()


# ============================
# SECTION 5 — FINAL POLISH
# ============================

def normalize_text(text: str) -> str:
    """
    Small helper to normalize user input.
    Removes extra spaces and lowercases safely.
    """
    return " ".join(text.strip().split()).lower()


def graceful_shutdown():
    """
    Ensures the assistant shuts down cleanly:
    - Stops input loops
    - Drains TTS queue
    - Stops worker thread
    - Prints final message
    """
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
    """
    Wraps any function call in a safety net.
    Prevents unexpected crashes from killing the assistant.
    """
    try:
        return func(*args, **kwargs)
    except Exception as e:
        safe_print(f"An unexpected error occurred: {e}")
        return None


# Optional: future expansion hook
def future_feature_placeholder():
    """
    Placeholder for future upgrades.
    """
    pass