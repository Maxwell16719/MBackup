import speech_recognition as sr

recognizer = sr.Recognizer()

mic_index = 24  # <-- change this each time

print(f"Testing mic {mic_index}...")

try:
    with sr.Microphone(device_index=mic_index) as source:
        print("Mic opened. Listening...")
        recognizer.adjust_for_ambient_noise(source, duration=1)
        audio = recognizer.listen(source, timeout=5, phrase_time_limit=3)
        print("Captured audio!")
except Exception as e:
    print("Failed:", e)