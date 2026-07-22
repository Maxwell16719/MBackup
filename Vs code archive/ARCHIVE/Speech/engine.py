import asyncio
import edge_tts
from playsound import playsound
import os

async def speak(text, voice="en-US-AriaNeural"):
    output = "voice.mp3"

    # Generate the MP3
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(output)

    # Play it
    playsound(output)

    # Delete it right after playback
    if os.path.exists(output):
        os.remove(output)

asyncio.run(speak("Hello! I am Python! And this is a human sounding voice test."))