import os
import time
import requests
import zipfile
from tkinter import Tk, Button, Label, filedialog, messagebox, ttk

API_KEY = "vqRrfTjHBG6wCdtBeYdz2ZYk"  # your remove.bg API key

def remove_bg_api(input_path):
    with open(input_path, "rb") as file:
        response = requests.post(
            "https://api.remove.bg/v1.0/removebg",
            files={"image_file": file},
            data={"size": "auto"},
            headers={"X-Api-Key": API_KEY},
        )

    if response.status_code == 200:
        return response.content
    else:
        print(f"Error ({response.status_code}): {response.text}")
        return None

def import_photos(progress_bar, status_label):
    file_paths = filedialog.askopenfilenames(
        title="Select photos",
        filetypes=[("Image Files", "*.png *.jpg *.jpeg *.webp *.bmp")]
    )

    if not file_paths:
        messagebox.showinfo("No files", "No photos selected.")
        return

    output_files = []
    temp_folder = "temp_bg_removed"
    os.makedirs(temp_folder, exist_ok=True)

    total_files = len(file_paths)
    progress_bar["maximum"] = total_files

    start_time = time.time()

    for index, f in enumerate(file_paths, start=1):
        status_label.config(text=f"Processing {index}/{total_files}: {os.path.basename(f)}")
        progress_bar["value"] = index
        progress_bar.update()

        result = remove_bg_api(f)

        if result:
            base = os.path.basename(f)
            name, _ = os.path.splitext(base)
            out_path = os.path.join(temp_folder, f"{name}_nobg.png")

            with open(out_path, "wb") as out:
                out.write(result)

            output_files.append(out_path)

        elapsed = time.time() - start_time
        avg_time = elapsed / index
        remaining = avg_time * (total_files - index)
        files_per_min = index / elapsed * 60 if elapsed > 0 else 0

        eta_text = f"ETA: {int(remaining)}s | {files_per_min:.1f} files/min"
        status_label.config(text=eta_text)
        progress_bar.update()

    if not output_files:
        messagebox.showerror("Error", "No images were processed.")
        return

    save_zip(output_files, temp_folder, status_label)

def save_zip(files, temp_folder, status_label):
    zip_path = filedialog.asksaveasfilename(
        title="Save ZIP file",
        defaultextension=".zip",
        filetypes=[("ZIP Files", "*.zip")]
    )

    if not zip_path:
        messagebox.showinfo("Cancelled", "Save cancelled.")
        return

    status_label.config(text="Creating ZIP...")
    with zipfile.ZipFile(zip_path, "w") as zipf:
        for f in files:
            zipf.write(f, os.path.basename(f))

    status_label.config(text="Cleaning up...")
    for f in files:
        os.remove(f)
    os.rmdir(temp_folder)

    status_label.config(text="Done!")
    messagebox.showinfo("Done", f"ZIP saved:\n{zip_path}")

def main_gui():
    root = Tk()
    root.title("Background Remover")
    root.geometry("600x450")  # <- updated size

    Label(root, text="Remove Background from Photos", font=("Arial", 18)).pack(pady=20)

    progress_bar = ttk.Progressbar(root, length=500)
    progress_bar.pack(pady=20)

    status_label = Label(root, text="Waiting...", font=("Arial", 12))
    status_label.pack(pady=10)

    Button(
        root,
        text="Import Photos",
        font=("Arial", 16),
        command=lambda: import_photos(progress_bar, status_label)
    ).pack(pady=20)

    root.mainloop()

if __name__ == "__main__":
    main_gui()
