import os
from tkinter import *
from tkinter import ttk, filedialog
from compressor import VideoCompressor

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
        ttk.Combobox(root, textvariable=self.codec_var, values=["h264", "h265"]).pack()

        # GPU selection
        self.gpu_var = StringVar(value="CPU")
        ttk.Label(root, text="GPU:").pack()
        ttk.Combobox(root, textvariable=self.gpu_var, values=["CPU", "NVIDIA", "AMD", "INTEL"]).pack()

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

root = Tk()
App(root)
root.mainloop()
