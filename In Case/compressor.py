import subprocess
import threading
import time
import re
import os
import signal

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

class VideoCompressor:
    def __init__(self):
        self.process = None
        self.paused = False
        self.cancelled = False

    def pause(self):
        if self.process:
            self.paused = True
            self.process.send_signal(signal.SIGSTOP)

    def resume(self):
        if self.process:
            self.paused = False
            self.process.send_signal(signal.SIGCONT)

    def cancel(self):
        self.cancelled = True
        if self.process:
            self.process.kill()

    def compress(self, input_path, output_path, codec, gpu, progress_callback, eta_callback, done_callback):
        def run():
            try:
                duration = get_duration(input_path)
            except Exception as e:
                done_callback(f"Error: {e}")
                return

            start_time = time.time()

            # GPU selection
            if gpu == "NVIDIA":
                vcodec = "h264_nvenc" if codec == "h264" else "hevc_nvenc"
            elif gpu == "AMD":
                vcodec = "h264_amf" if codec == "h264" else "hevc_amf"
            elif gpu == "INTEL":
                vcodec = "h264_qsv" if codec == "h264" else "hevc_qsv"
            else:
                vcodec = "libx264" if codec == "h264" else "libx265"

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
