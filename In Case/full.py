import subprocess
import threading
import time
import re
import os
import signal
from tkinter import *
from tkinter import ttk, filedialog

# -----------------------------
# FFmpeg Helpers
# -----------------------------

TIME_REGEX = re.compile(r"time=(\d+):(\d+):(\d+\.\d+)")

def parse_time(line):
    match = TIME_REGEX.search(line)
    if not match:
        return None
    h, m, s = match.groups()
    return int(h)*3600 + int(m)*60 + float(s)

def get_duration(path):
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        path
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out = result.stdout.strip()
    if out == "":
        raise RuntimeError(f"ffprobe failed for: {path}")
    return float(out)

# -----------------------------
# Compressor Class
# -----------------------------

class VideoCompressor:
    def __init__(self):
        self.process = None
        self.paused = False
        self.cancelled = False

    def pause(self):
        if self.process:
            self.paused = True
            try:
                self.process.send_signal(signal.SIGSTOP)
            except:
                pass

    def resume(self):
        if self.process:
            self.paused = False
            try:
                self.process.send_signal(signal.SIGCONT)
            except:
                pass

    def cancel(self):
        self.cancelled = True
        if self.process:
            try:
                self.process.kill()
            except:
                pass

    def compress(self, input_path, output_path, codec, gpu, progress_callback, eta_callback, done_callback):
        def run():
            try:
                duration = get_duration(input_path)
            except Exception as e:
                done_callback(f"Error: {e}")
                return

            start_time = time.time()

            # GPU selection
            if gpu == "INTEL_ARC":
                # Arc supports AV1, HEVC, H.264 via QSV
                if codec == "av1":
                    vcodec = "av1_qsv"
                elif codec == "h265":
                    vcodec = "hevc_qsv"
                else:
                    vcodec = "h264_qsv"

            elif gpu == "INTEL":
                vcodec = "h264_qsv" if codec == "h264" else "hevc_qsv"

            else:
                # CPU fallback
                if codec == "av1":
                    vcodec = "libsvtav1"
                elif codec == "h265":
                    vcodec = "libx265"
                else:
                    vcodec = "libx264"

            cmd = [
                "ffmpeg",
                "-i", input_path,
                "-vcodec", vcodec,
                "-crf", "23",
                "-preset", "slow",
                "-acodec", "aac",
                "-b:a", "128k",
                "-progress", "pipe:1",
                "-nostats",
                output_path
            ]

            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )

            for line in self.process.stdout:
                if self.cancelled:
                    done_callback("Cancelled")
                    return

                current = parse_time(line)
                if current is not None:
                    pct = (current / duration) * 100
                    progress_callback(pct)

                    remaining = duration - current
                    eta_callback(int(remaining))

            self.process.wait()
            done_callback("Done")

        threading.Thread(target=run, daemon=True).start()

# -----------------------------
# GUI
# -----------------------------

class App:
    def __init__(self, root):
        self.root = root
        self.root.title("Pro Video Compressor")

        self.comp = VideoCompressor()

        self.files = []
        self.output_folder = ""

        # File selection
        Button(root, text="Select Videos", command=self.select_files).pack(pady=5)

        # Output folder
        Button(root, text="Select Output Folder", command=self.select_output).pack(pady=5)

        # Codec selection
        self.codec_var = StringVar(value="h264")
        ttk.Label(root, text="Codec:").pack()
        ttk.Combobox(root, textvariable=self.codec_var, values=["h264", "h265", "av1"]).pack()

        # GPU selection
        self.gpu_var = StringVar(value="INTEL_ARC")
        ttk.Label(root, text="GPU Mode:").pack()
        ttk.Combobox(root, textvariable=self.gpu_var, values=["INTEL_ARC", "INTEL", "CPU"]).pack()

        # Progress bar
        self.progress = ttk.Progressbar(root, length=400)
        self.progress.pack(pady=10)

        # ETA label
        self.eta_label = Label(root, text="ETA: --")
        self.eta_label.pack()

        # Buttons
        Button(root, text="Start", command=self.start).pack(pady=5)
        Button(root, text="Pause", command=self.pause).pack(pady=5)
        Button(root, text="Resume", command=self.resume).pack(pady=5)
        Button(root, text="Cancel", command=self.cancel).pack(pady=5)

        # Status
        self.status = Label(root, text="")
        self.status.pack()

    def select_files(self):
        self.files = filedialog.askopenfilenames(
            title="Select Videos",
            filetypes=[("Video Files", "*.mp4 *.mov *.mkv *.avi *.flv *.wmv")]
        )
        self.status.config(text=f"{len(self.files)} files selected")

    def select_output(self):
        self.output_folder = filedialog.askdirectory(title="Select Output Folder")
        self.status.config(text=f"Output: {self.output_folder}")

    def start(self):
        if not self.files:
            self.status.config(text="No files selected")
            return
        if not self.output_folder:
            self.status.config(text="No output folder")
            return

        self.compress_next()

    def compress_next(self):
        if not self.files:
            self.status.config(text="All done")
            return

        file = self.files[0]
        name = os.path.basename(file)
        out = os.path.join(self.output_folder, f"{os.path.splitext(name)[0]}_compressed.mp4")

        self.status.config(text=f"Compressing {name}")

        self.comp.compress(
            file,
            out,
            self.codec_var.get(),
            self.gpu_var.get(),
            self.update_progress,
            self.update_eta,
            self.finish_file
        )

    def update_progress(self, pct):
        self.progress["value"] = pct
        self.progress.update()

    def update_eta(self, seconds):
        self.eta_label.config(text=f"ETA: {seconds}s")
        self.eta_label.update()

    def finish_file(self, msg):
        self.status.config(text=msg)
        self.files = self.files[1:]
        self.progress["value"] = 0
        self.root.after(500, self.compress_next)

    def pause(self):
        self.comp.pause()
        self.status.config(text="Paused")

    def resume(self):
        self.comp.resume()
        self.status.config(text="Resumed")

    def cancel(self):
        self.comp.cancel()
        self.status.config(text="Cancelled")

# -----------------------------
# Run App
# -----------------------------

root = Tk()
App(root)
root.mainloop()
