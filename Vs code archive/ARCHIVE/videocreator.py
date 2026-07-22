from flask import Flask, request, jsonify, send_file
import os
import time
import cv2
import numpy as np
from moviepy.editor import VideoFileClip, AudioFileClip
from threading import Thread

app = Flask(__name__)

OUTPUT_DIR = "output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

FRAME_COUNT = 120  # 4 seconds @30fps

progress = {
    "current_frame": 0,
    "total_frames": FRAME_COUNT,
    "start_time": None,
    "done": False
}

def generate_frame(i, description):
    img = np.zeros((720, 1280, 3), dtype=np.uint8)

    # Neon animated background
    color = (i * 2 % 255, 50, 255 - (i * 2 % 255))
    img[:] = color

    # Fake "3D character pulse"
    radius = 80 + int(20 * np.sin(i / 5))
    cv2.circle(img, (640, 360), radius, (0, 255, 255), 4)

    # Overlay story text
    cv2.putText(img, description[:50], (50, 680),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)

    return img

def generate_video(description, audio_path=None):
    global progress

    progress["start_time"] = time.time()
    progress["current_frame"] = 0
    progress["done"] = False

    frames = []

    for i in range(FRAME_COUNT):
        frame = generate_frame(i, description)
        frames.append(frame)

        progress["current_frame"] = i + 1
        time.sleep(0.03)  # simulate render time

    video_path = os.path.join(OUTPUT_DIR, "output.mp4")

    out = cv2.VideoWriter(
        video_path,
        cv2.VideoWriter_fourcc(*'mp4v'),
        30,
        (1280, 720)
    )

    for f in frames:
        out.write(f)

    out.release()

    # 🎵 ADD AUDIO IF PROVIDED
    final_path = os.path.join(OUTPUT_DIR, "final_output.mp4")

    if audio_path and os.path.exists(audio_path):
        video_clip = VideoFileClip(video_path)
        audio_clip = AudioFileClip(audio_path)

        # Trim audio to video length
        audio_clip = audio_clip.subclip(0, video_clip.duration)

        final = video_clip.set_audio(audio_clip)

        final.write_videofile(
            final_path,
            codec="libx264",
            audio_codec="aac"
        )
    else:
        final_path = video_path

    progress["done"] = True

@app.route("/")
def home():
    return send_file("index.html")

@app.route("/generate", methods=["POST"])
def generate():
    description = request.form.get("description", "Neon war scene")

    audio_file = request.files.get("audio")
    audio_path = None

    if audio_file:
        audio_path = os.path.join(OUTPUT_DIR, audio_file.filename)
        audio_file.save(audio_path)

    Thread(target=generate_video, args=(description, audio_path)).start()

    return jsonify({"status": "started"})

@app.route("/progress")
def get_progress():
    if progress["start_time"]:
        elapsed = time.time() - progress["start_time"]
        fps = progress["current_frame"] / elapsed if elapsed > 0 else 0
        remaining = (progress["total_frames"] - progress["current_frame"]) / fps if fps > 0 else 0
    else:
        elapsed = 0
        remaining = 0

    return jsonify({
        **progress,
        "elapsed": round(elapsed, 2),
        "remaining": round(remaining, 2)
    })

@app.route("/video")
def get_video():
    path = os.path.join(OUTPUT_DIR, "final_output.mp4")
    return send_file(path, as_attachment=True)

if __name__ == "__main__":
    app.run(debug=True)