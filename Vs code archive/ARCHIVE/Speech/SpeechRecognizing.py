import speech_recognition as sr

WAKE_WORD = "hey python"

recognizer = sr.Recognizer()

def listen_for_wake_word():
    with sr.Microphone(device_index=12) as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.5)
        print("Waiting for wake word...")

        audio = recognizer.listen(source)
        try:
            text = recognizer.recognize_google(audio).lower().strip()
            print("Heard:", text)
            return text == WAKE_WORD
        except:
            return False

def listen_for_command():
    with sr.Microphone(device_index=12) as source:
        print("Listening for your command...")
        recognizer.adjust_for_ambient_noise(source, duration=0.5)
        audio = recognizer.listen(source, phrase_time_limit=6)
        try:
            text = recognizer.recognize_google(audio)
            print("You said:", text)
        except Exception as e:
            print("Error:", e)

# Main loop
while True:
    if listen_for_wake_word():
        print("Wake word detected!")
        listen_for_command()