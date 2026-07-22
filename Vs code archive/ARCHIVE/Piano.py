import pygame
import numpy as np
import aubio
import math

# Initialize Pygame
pygame.init()

# Screen dimensions
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 600

# Colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GRAY = (200, 200, 200)

# Piano key settings
NUM_KEYS = 21
KEY_WIDTH = SCREEN_WIDTH // NUM_KEYS
KEY_HEIGHT = 150

# Bar settings
BAR_WIDTH = KEY_WIDTH
BAR_HEIGHT = 20
BAR_SPEED = 5

# Sound settings
SAMPLE_RATE = 44100
NOTE_DURATION = 0.5  # seconds

# Initialize screen
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Piano Visualizer with Detailed Note Log")

# Initialize mixer
pygame.mixer.pre_init(SAMPLE_RATE, -16, 2, 512)
pygame.mixer.init()

clock = pygame.time.Clock()

# Frequencies for 21 piano keys (C4 to A5)
BASE_FREQUENCY = 261.63  # Middle C (C4)
frequencies = [BASE_FREQUENCY * (2 ** (i / 12)) for i in range(NUM_KEYS)]

NOTE_NAMES = [
    "C4", "C#4", "D4", "D#4", "E4", "F4", "F#4", "G4", "G#4", "A4",
    "A#4", "B4", "C5", "C#5", "D5", "D#5", "E5", "F5", "F#5", "G5", "G#5"
]

def freq_to_key_index(freq):
    if freq <= 0:
        return None
    closest_index = min(range(len(frequencies)), key=lambda i: abs(frequencies[i] - freq))
    return closest_index

def key_index_to_note_name(index):
    if 0 <= index < len(NOTE_NAMES):
        return NOTE_NAMES[index]
    return "Unknown"

# Generate stereo sine wave sound for a given frequency
def generate_sine_wave(frequency, duration=NOTE_DURATION, sample_rate=SAMPLE_RATE):
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    wave = 0.5 * np.sin(2 * np.pi * frequency * t)
    audio = np.array(wave * 32767, dtype=np.int16)
    stereo_audio = np.column_stack((audio, audio))
    sound = pygame.sndarray.make_sound(stereo_audio)
    return sound

class PianoKey:
    def __init__(self, index, x, y, width, height, frequency):
        self.index = index
        self.rect = pygame.Rect(x, y, width, height)
        self.frequency = frequency
        self.color = WHITE
        self.sound = generate_sine_wave(frequency)
        self.is_playing = False

    def draw(self, surface):
        pygame.draw.rect(surface, self.color, self.rect)
        pygame.draw.rect(surface, BLACK, self.rect, 2)

    def play_sound(self):
        if not self.is_playing:
            self.sound.play(fade_ms=50)
            self.is_playing = True

    def stop_sound(self):
        if self.is_playing:
            self.sound.fadeout(100)
            self.is_playing = False

class Bar:
    def __init__(self, key_index, color):
        self.key_index = key_index
        self.color = color
        self.x = key_index * KEY_WIDTH
        self.y = -BAR_HEIGHT
        self.rect = pygame.Rect(self.x, self.y, BAR_WIDTH, BAR_HEIGHT)
        self.hit = False

    def update(self):
        self.y += BAR_SPEED
        self.rect.y = int(self.y)

    def draw(self, surface):
        pygame.draw.rect(surface, self.color, self.rect)

keys = []
for i in range(NUM_KEYS):
    key = PianoKey(i, i * KEY_WIDTH, SCREEN_HEIGHT - KEY_HEIGHT, KEY_WIDTH, KEY_HEIGHT, frequencies[i])
    keys.append(key)

bar_colors = [
    (255, 0, 0), (255, 127, 0), (255, 255, 0), (0, 255, 0), (0, 0, 255),
    (75, 0, 130), (148, 0, 211), (255, 20, 147), (0, 255, 255), (255, 105, 180),
    (139, 69, 19), (0, 128, 128), (128, 0, 128), (0, 100, 0), (255, 69, 0),
    (0, 191, 255), (218, 112, 214), (154, 205, 50), (255, 182, 193), (0, 250, 154),
    (70, 130, 180)
]

MAX_SIMULTANEOUS_SOUNDS = 2
playing_keys = set()

def detect_notes(wav_path):
    win_s = 2048
    hop_s = 512

    source = aubio.source(wav_path, SAMPLE_RATE, hop_s)
    onset_o = aubio.onset("default", win_s, hop_s, SAMPLE_RATE)
    pitch_o = aubio.pitch("default", win_s, hop_s, SAMPLE_RATE)
    pitch_o.set_unit("Hz")
    pitch_o.set_silence(-40)

    notes_raw = []
    total_frames = 0
    while True:
        samples, read = source()
        if onset_o(samples):
            pitch = pitch_o(samples)[0]
            confidence = pitch_o.get_confidence()
            if confidence > 0.5 and pitch > 0:
                time_ms = int(total_frames / SAMPLE_RATE * 1000)
                notes_raw.append({
                    "time_ms": time_ms,
                    "pitch": pitch,
                    "confidence": confidence
                })
        total_frames += read
        if read < hop_s:
            break

    # Assign key index and note name
    for note in notes_raw:
        note["key_index"] = freq_to_key_index(note["pitch"])
        note["note_name"] = key_index_to_note_name(note["key_index"]) if note["key_index"] is not None else "Unknown"

    # Estimate durations by difference in onset times per key
    durations = {}
    last_time_for_key = {}
    for i, note in enumerate(notes_raw):
        key = note["key_index"]
        if key is not None:
            if key in last_time_for_key:
                prev_index = last_time_for_key[key]
                durations[prev_index] = note["time_ms"] - notes_raw[prev_index]["time_ms"]
            last_time_for_key[key] = i
    # For last notes without next onset, assign default duration
    for i in range(len(notes_raw)):
        if i not in durations:
            durations[i] = int(NOTE_DURATION * 1000)

    # Add durations to notes
    for i, note in enumerate(notes_raw):
        note["duration_ms"] = durations.get(i, int(NOTE_DURATION * 1000))

    return notes_raw

def write_notes_to_file(notes, filename):
    with open(filename, "w", encoding="utf-8") as f:
        f.write("Timestamp(ms)\tNoteName\tFrequency(Hz)\tConfidence\tDuration(ms)\tKeyIndex\tAdditionalInfo\n")
        for note in notes:
            additional = f"OnsetStrength=N/A"
            line = f"{note['time_ms']}\t{note['note_name']}\t{note['pitch']:.2f}\t{note['confidence']:.2f}\t{note['duration_ms']}\t{note['key_index']}\t{additional}\n"
            f.write(line)

def read_notes_from_file(filename):
    notes = []
    with open(filename, "r", encoding="utf-8") as f:
        header = f.readline()  # skip header
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) < 7:
                continue
            note = {
                "time_ms": int(parts[0]),
                "note_name": parts[1],
                "pitch": float(parts[2]),
                "confidence": float(parts[3]),
                "duration_ms": int(parts[4]),
                "key_index": int(parts[5]),
                "additional_info": parts[6]
            }
            notes.append(note)
    return notes

# Replace with your WAV file path here (use raw string or double backslashes):
wav_file_path = r"C:\Users\helen\OneDrive\Documents\VS Code\Music one spectere.wav"
note_log_file = "detected_notes_log.txt"

print("Detecting notes from audio, please wait...")
detected_notes = detect_notes(wav_file_path)
print(f"Detected {len(detected_notes)} notes.")

print(f"Writing detailed note log to {note_log_file} ...")
write_notes_to_file(detected_notes, note_log_file)

print(f"Reading note log back from {note_log_file} ...")
notes_for_visualization = read_notes_from_file(note_log_file)

# Load and play WAV file
try:
    pygame.mixer.music.load(wav_file_path)
    pygame.mixer.music.play()
except Exception as e:
    print(f"Error loading or playing WAV file: {e}")

running = True
start_time = pygame.time.get_ticks()
current_note_index = 0
bars = []

while running:
    dt = clock.tick(60)
    current_time = pygame.time.get_ticks() - start_time

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    # Spawn bars based on detected notes timing
    while current_note_index < len(notes_for_visualization) and notes_for_visualization[current_note_index]["time_ms"] <= current_time:
        key_index = notes_for_visualization[current_note_index]["key_index"]
        color = bar_colors[key_index % len(bar_colors)]
        bars.append(Bar(key_index, color))
        current_note_index += 1

    screen.fill(GRAY)

    # Update and draw bars
    for bar in bars[:]:
        bar.update()
        bar.draw(screen)

        key = keys[bar.key_index]
        if not bar.hit and bar.rect.colliderect(key.rect):
            bar.hit = True
            if len(playing_keys) < MAX_SIMULTANEOUS_SOUNDS or bar.key_index in playing_keys:
                if key.is_playing:
                    key.stop_sound()
                key.play_sound()
                playing_keys.add(bar.key_index)

        if bar.y > SCREEN_HEIGHT:
            bars.remove(bar)
            key.stop_sound()
            if bar.key_index in playing_keys:
                playing_keys.remove(bar.key_index)

    # Draw piano keys
    for key in keys:
        key.draw(screen)

    pygame.display.flip()

pygame.quit()