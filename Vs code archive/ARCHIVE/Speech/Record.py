import speech_recognition as sr

index = 12  # change to 6, 12, 24

r = sr.Recognizer()

with sr.Microphone(device_index=index) as source:
    print(f"Recording from device {index}...")
    audio = r.record(source, duration=3)

with open(f"test_{index}.wav", "wb") as f:
    f.write(audio.get_wav_data())

print("Saved test file.")