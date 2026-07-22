# ============================================================
# FULL PYTHON ASSISTANT WITH MEMORY + LOGGING (HYBRID, NATURAL)
# ============================================================

import threading
import queue
import sys
import subprocess
import re
import time
import asyncio
import pyautogui
import pyttsx3
from playsound import playsound
import speech_recognition as sr
import json
import os

pyautogui.FAILSAFE = False

# -----------------------------
# Global state
# -----------------------------
voice_recognition_enabled = False
spoken_responses_enabled = False
pending_question = None  # For A/B/C/D answer style
pending_memory_candidate = None  # (key, value) waiting for confirmation
awaiting_memory_confirmation = False

tts_task_queue = queue.Queue()
shutdown_event = threading.Event()

MEMORY_TEXT_FILE = "memory.txt"
MEMORY_JSON_FILE = "memory.json"
CONVERSATION_LOG_FILE = "conversation_log.txt"

# ============================================================
# LOGGING + MEMORY UTILITIES
# ============================================================

def log_conversation(role: str, text: str):
    """Append conversation lines to a separate log file."""
    try:
        with open(CONVERSATION_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{role.upper()}: {text}\n")
    except Exception:
        pass

def load_memory_json():
    """Load structured memory from JSON file."""
    if not os.path.exists(MEMORY_JSON_FILE):
        return {}
    try:
        with open(MEMORY_JSON_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_memory_json(memory_data):
    """Save structured memory to JSON file."""
    try:
        with open(MEMORY_JSON_FILE, "w", encoding="utf-8") as f:
            json.dump(memory_data, f, indent=2)
    except Exception:
        pass

def append_memory_text(line: str):
    """Append a human-readable memory line to memory.txt."""
    try:
        with open(MEMORY_TEXT_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass

def overwrite_memory_text(lines):
    """Overwrite memory.txt with given lines."""
    try:
        with open(MEMORY_TEXT_FILE, "w", encoding="utf-8") as f:
            for line in lines:
                f.write(line + "\n")
    except Exception:
        pass

def read_memory_text():
    """Read all lines from memory.txt."""
    if not os.path.exists(MEMORY_TEXT_FILE):
        return []
    try:
        with open(MEMORY_TEXT_FILE, "r", encoding="utf-8") as f:
            return [line.strip() for line in f.readlines() if line.strip()]
    except Exception:
        return []

def add_memory(key: str, value: str):
    """Add or update a memory in both text and JSON."""
    key = key.strip().lower()
    value = value.strip()

    # JSON memory
    memory_data = load_memory_json()
    if key in memory_data:
        existing = memory_data[key]
        if isinstance(existing, list):
            if value not in existing:
                existing.append(value)
        else:
            if existing != value:
                memory_data[key] = [existing, value]
    else:
        memory_data[key] = value
    save_memory_json(memory_data)

    # Text memory (simple key = value)
    lines = read_memory_text()
    updated = False
    new_lines = []
    for line in lines:
        if line.lower().startswith(key + " ="):
            new_lines.append(f"{key} = {value}")
            updated = True
        else:
            new_lines.append(line)
    if not updated:
        new_lines.append(f"{key} = {value}")
    overwrite_memory_text(new_lines)

def clear_all_memory():
    """Clear all memory files."""
    try:
        if os.path.exists(MEMORY_TEXT_FILE):
            os.remove(MEMORY_TEXT_FILE)
    except Exception:
        pass
    try:
        if os.path.exists(MEMORY_JSON_FILE):
            os.remove(MEMORY_JSON_FILE)
    except Exception:
        pass

def describe_memory():
    """Return a human-readable summary of memory."""
    lines = read_memory_text()
    if not lines:
        return "I don't have anything remembered yet."
    return "Here is what I remember:\n" + "\n".join(lines)

def detect_memory_fact(text: str):
    """
    Very simple detection of personal facts.
    Returns (key, value) or None.
    Examples:
      'my favorite color is blue' -> ('favorite_color', 'blue')
      'my dog is named luna' -> ('dog', 'luna')
    """
    lowered = text.lower()

    # Pattern: "my X is Y"
    m = re.match(r"my\s+(.+?)\s+is\s+(.+)", lowered)
    if m:
        raw_key = m.group(1).strip()
        value = m.group(2).strip()
        key = raw_key.replace(" ", "_")
        return (key, value)

    # Pattern: "i have a dog named luna"
    m2 = re.match(r"i\s+have\s+a\s+(.+?)\s+named\s+(.+)", lowered)
    if m2:
        raw_key = m2.group(1).strip()
        value = m2.group(2).strip()
        key = raw_key.replace(" ", "_")
        return (key, value)

    return None

def is_natural_yes(text: str) -> bool:
    """Natural-mode YES detection."""
    lowered = text.lower().strip()
    yes_words = ["yes", "y", "yeah", "yep", "sure", "ok", "okay", "please do", "go ahead", "of course"]
    return any(lowered == w or lowered.startswith(w + " ") for w in yes_words)

def is_natural_no(text: str) -> bool:
    """Natural-mode NO detection."""
    lowered = text.lower().strip()
    no_words = ["no", "n", "nah", "nope", "don't", "do not", "stop", "ignore that", "no thanks", "no thank you"]
    return any(lowered == w or lowered.startswith(w + " ") for w in no_words)

# ============================================================
# STARTUP SYSTEM
# ============================================================

def ask_yes_no(prompt: str) -> bool:
    """Ask user a yes/no question."""
    while True:
        answer = input(prompt).strip().lower()
        if answer in ("yes", "y"):
            return True
        if answer in ("no", "n"):
            return False
        print("Please answer 'yes' or 'no'.")

def print_startup_instructions(voice_mode: bool):
    """Prints instructions after startup."""
    print()
    if voice_mode:
        print("Assistant running. Say or type 'hey python' to wake me up.")
    else:
        print("Assistant running in typed-only mode. Type your commands directly.")

    print("Type 'End' anytime to stop the program.\n")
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
        "type hello",
        "remember my favorite color is blue",
        "what do you remember",
        "End"
    ]
    for ex in examples:
        print(" ", ex)
    print()

def startup_sequence():
    """Runs the initial setup questions."""
    global voice_recognition_enabled, spoken_responses_enabled

    print("Welcome to your Python assistant.\n")

    voice_recognition_enabled = ask_yes_no("Enable voice recognition? (yes/no): ")
    spoken_responses_enabled = ask_yes_no("Enable spoken responses? (yes/no): ")

    print()
    print("Voice recognition enabled." if voice_recognition_enabled else "Voice recognition disabled.")
    print("Spoken responses enabled." if spoken_responses_enabled else "Spoken responses disabled.")
    print()

    print_startup_instructions(voice_mode=voice_recognition_enabled)

# ============================================================
# OUTPUT SYSTEM (TTS + TYPEWRITER)
# ============================================================

fallback_engine = pyttsx3.init()

def typewriter_print(text: str, delay: float = 0.015):
    """Prints text with a typewriter effect."""
    for char in text:
        print(char, end="", flush=True)
        time.sleep(delay)
    print()

async def speak_edge_tts(text: str):
    """Speaks text using Edge TTS."""
    try:
        import edge_tts
        communicate = edge_tts.Communicate(text, "en-US-AriaNeural")
        await communicate.save("voice.mp3")
        playsound("voice.mp3")
    except Exception:
        fallback_engine.say(text)
        fallback_engine.runAndWait()

def enqueue_tts(text: str):
    """Adds text to the TTS queue."""
    tts_task_queue.put(text)

def safe_print(text: str):
    """Unified print + log function for assistant messages."""
    print(text)
    log_conversation("assistant", text)

def tts_worker():
    """Background thread that processes TTS tasks."""
    while not shutdown_event.is_set():
        try:
            text = tts_task_queue.get(timeout=0.1)
        except queue.Empty:
            continue

        if not spoken_responses_enabled:
            typewriter_print(text)
        else:
            try:
                asyncio.run(speak_edge_tts(text))
            except Exception:
                fallback_engine.say(text)
                fallback_engine.runAndWait()

        tts_task_queue.task_done()

# Start TTS thread
threading.Thread(target=tts_worker, daemon=True).start()

# ============================================================
# COMMAND PARSER
# ============================================================

def is_medical_question(text: str) -> bool:
    """Detects medical questions (safety)."""
    medical_keywords = [
        "injury", "hurt", "pain", "jammed", "sprain", "burn",
        "cut", "bleeding", "dizzy", "sick", "medicine", "treat",
        "treatment", "heal", "healing", "bandage", "first aid"
    ]
    return any(word in text.lower() for word in medical_keywords)

def evaluate_math(expr: str):
    """Safely evaluates math expressions."""
    try:
        return str(eval(expr, {"__builtins__": {}}, {}))
    except Exception:
        return None

# REAL WORKING WINDOWS COMMANDS
known_apps = {
    "notepad": "notepad",
    "calculator": "calc",
    "file explorer": "explorer",
    "paint": "mspaint",
    "camera": "start microsoft.windows.camera:",
    "settings": "start ms-settings:",
    "command prompt": "cmd",
    "powershell": "powershell",
    "vscode": "code",
    "chrome": "chrome"
}

def open_app(app_name: str):
    """Opens known Windows apps."""
    app = known_apps.get(app_name)
    if not app:
        safe_print(f"Unknown app: {app_name}")
        return
    try:
        subprocess.Popen(app, shell=True)
        safe_print(f"Opening {app_name}")
    except Exception:
        safe_print(f"Failed to open {app_name}")

def is_general_question(text: str) -> bool:
    """Detects general questions."""
    cleaned = text.lower().strip()
    if cleaned.endswith("?"):
        return True
    question_words = ["what", "why", "how", "when", "who", "where", "which", "explain"]
    return any(cleaned.startswith(w) for w in question_words)

def ask_answer_style():
    """Asks user to choose A/B/C/D."""
    safe_print("How would you like me to answer that?")
    safe_print("A) Short")
    safe_print("B) Medium")
    safe_print("C) Detailed")
    safe_print("D) Search online (no Chrome)")

def generate_answer(question: str, style: str):
    """Generates answers for general questions."""
    q = question.lower()

    if "basketball" in q:
        if style == "a":
            return "Basketball is a sport where two teams try to score by shooting a ball into a hoop."
        if style == "b":
            return "Basketball is played by two teams of five players. The goal is to score by shooting the ball into the opponent’s hoop."
        if style == "c":
            return ("Basketball is a team sport played by two teams of five players. "
                    "Players advance the ball by dribbling or passing, and score by shooting into a raised hoop.")
        if style == "d":
            return "Online summary: Basketball is a team sport where players score by shooting a ball into a hoop."

    return f"I don't have built-in info for that, but here's a summary: {question}"

def handle_memory_commands(cleaned: str, original: str) -> bool:
    """
    Handle explicit memory commands.
    Returns True if the command was handled.
    """
    global pending_memory_candidate, awaiting_memory_confirmation

    # "remember ..." explicit
    if cleaned.startswith("remember "):
        fact = original[8:].strip()
        candidate = detect_memory_fact(fact)
        if candidate:
            pending_memory_candidate = candidate
            awaiting_memory_confirmation = True
            safe_print(f"You said: '{fact}'. Do you want me to remember that?")
        else:
            # Fallback: store whole sentence under 'note'
            pending_memory_candidate = ("note", fact)
            awaiting_memory_confirmation = True
            safe_print(f"You said: '{fact}'. Do you want me to remember this as a note?")
        return True

    # "what do you remember"
    if "what do you remember" in cleaned:
        summary = describe_memory()
        safe_print(summary)
        return True

    # "forget everything"
    if "forget everything" in cleaned:
        clear_all_memory()
        safe_print("Okay, I forgot everything I had stored.")
        return True

    return False

def parse_command(text: str):
    """Main command parser."""
    global pending_question, pending_memory_candidate, awaiting_memory_confirmation

    cleaned = text.strip().lower()

    # If we are waiting for memory confirmation
    if awaiting_memory_confirmation and pending_memory_candidate:
        if is_natural_yes(cleaned):
            key, value = pending_memory_candidate
            add_memory(key, value)
            safe_print(f"Got it. I'll remember that your {key.replace('_', ' ')} is {value}.")
            pending_memory_candidate = None
            awaiting_memory_confirmation = False
            return
        elif is_natural_no(cleaned):
            safe_print("Okay, I won't remember that.")
            pending_memory_candidate = None
            awaiting_memory_confirmation = False
            return
        else:
            safe_print("Please answer yes or no. Do you want me to remember that?")
            return

    # If waiting for A/B/C/D
    if pending_question:
        if cleaned in ("a", "b", "c", "d"):
            answer = generate_answer(pending_question, cleaned)
            safe_print(answer)
            pending_question = None
            return
        else:
            safe_print("Please choose A, B, C, or D.")
            return

    # END
    if cleaned == "end":
        shutdown_event.set()
        safe_print("Shutting down...")
        return

    # GREETINGS
    if cleaned in ("hi", "hello", "hey", "yo", "sup", "ok", "okay", "alright"):
        safe_print("Hello Helena.")
        return

    # MEDICAL
    if is_medical_question(cleaned):
        safe_print(f"You asked about: {text}")
        return

    # EXPLICIT MEMORY COMMANDS
    if handle_memory_commands(cleaned, text):
        return

    # AUTOMATIC MEMORY DETECTION (with confirmation)
    auto_candidate = detect_memory_fact(text)
    if auto_candidate:
        pending_memory_candidate = auto_candidate
        awaiting_memory_confirmation = True
        key, value = auto_candidate
        pretty_key = key.replace("_", " ")
        safe_print(f"You said your {pretty_key} is {value}. Do you want me to remember that?")
        return

    # OPEN APP
    if cleaned.startswith("open "):
        target = cleaned[5:].strip()
        open_app(target)
        return

    # SCREENSHOT
    if cleaned == "take a screenshot":
        screenshot = pyautogui.screenshot()
        screenshot.save("screenshot.png")
        safe_print("Screenshot saved.")
        return

    # TYPE
    if cleaned.startswith("type "):
        to_type = text[5:]
        pyautogui.write(to_type)
        safe_print(f"Typing '{to_type}'")
        return

    # SEARCH
    if cleaned.startswith("search "):
        query = cleaned.replace("search", "").replace("for", "").strip()
        safe_print(f"You asked about: {query}")
        return

    # RAW MATH
    if re.match(r"^[0-9\+\-\*/\(\) ]+$", cleaned):
        result = evaluate_math(cleaned)
        if result is not None:
            safe_print(f"The answer is {result}")
            return

    # "WHAT IS" MATH
    if cleaned.startswith("what is "):
        expr = cleaned[8:].strip()
        result = evaluate_math(expr)
        if result is not None:
            safe_print(f"The answer is {result}")
            return

    # GENERAL QUESTION
    if is_general_question(text):
        pending_question = text
        ask_answer_style()
        return

    safe_print("I didn't understand that.")

# ============================================================
# INPUT SYSTEM (VOICE + TYPED)
# ============================================================

recognizer = sr.Recognizer()
microphone = sr.Microphone()

def process_command_and_queue(text: str):
    """Processes typed or spoken commands."""
    log_conversation("user", text)
    parse_command(text)

def typed_input_loop():
    """Handles typed input."""
    while not shutdown_event.is_set():
        user_input = input(">").strip()
        if not user_input:
            continue
        process_command_and_queue(user_input)

def voice_input_loop():
    """Handles voice input."""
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

# ============================================================
# MAIN LOOP
# ============================================================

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

# ============================================================
# LAUNCHER (REQUIRED)
# ============================================================

if __name__ == "__main__":
    startup_sequence()
    main()