import os
import json
import shutil
import threading
import base64
import time
import zstandard as zstd
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.backends import default_backend
from secrets import token_bytes
import tkinter as tk
from tkinter import simpledialog, messagebox
from tkinter.ttk import Progressbar, Style

# ==============================
# CONFIG
# ==============================

OUTPUT_FOLDER_ON_DECRYPT = r"C:\Users\helen\OneDrive\Documents\Desktop"
FOLDER_TO_PACK = r"C:\Users\helen\OneDrive\Documents\Desktop\test"
ENPACK_PATH = os.path.join(OUTPUT_FOLDER_ON_DECRYPT, "test.encpack")

CHUNK_SIZE = 64 * 1024 * 1024  # 64MB

# ==============================
# GUI SAFE HELPERS
# ==============================

def safe_update_progress(value):
    root.after(0, lambda: progress_bar.config(value=value))

def safe_set_status(text):
    root.after(0, lambda: status_label.config(text=text))

def safe_set_eta(text):
    root.after(0, lambda: eta_label.config(text=text))

def gui_info(title, msg):
    root.after(0, lambda: messagebox.showinfo(title, msg))

def gui_error(title, msg):
    root.after(0, lambda: messagebox.showerror(title, msg))

# ==============================
# CRYPTO (AES‑256)
# ==============================

def derive_key_from_pin(pin: str, salt: bytes) -> bytes:
    kdf = Scrypt(
        salt=salt,
        length=32,  # AES‑256
        n=2**14,
        r=8,
        p=1,
        backend=default_backend()
    )
    return kdf.derive(pin.encode())

def compress_data(data: bytes) -> bytes:
    return zstd.ZstdCompressor(level=10).compress(data)

def decompress_data(data: bytes) -> bytes:
    return zstd.ZstdDecompressor().decompress(data)

def encrypt_chunk(chunk: bytes, key: bytes):
    aesgcm = AESGCM(key)
    nonce = token_bytes(12)
    encrypted = aesgcm.encrypt(nonce, chunk, None)
    return nonce, encrypted

def decrypt_chunk(nonce: bytes, encrypted: bytes, key: bytes):
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, encrypted, None)

# ==============================
# PACK / UNPACK FOLDER (BASE64)
# ==============================

def pack_folder(folder_path: str) -> bytes:
    file_map = {}
    files_list = []

    for root_dir, _, files in os.walk(folder_path):
        for f in files:
            files_list.append(os.path.join(root_dir, f))

    total = len(files_list) or 1
    count = 0

    safe_set_status(f"Packing {total} files...")
    for full_path in files_list:
        rel_path = os.path.relpath(full_path, folder_path)
        with open(full_path, "rb") as file:
            raw_bytes = file.read()
            b64 = base64.b64encode(raw_bytes).decode("utf-8")
            file_map[rel_path] = b64

        count += 1
        safe_update_progress(int((count / total) * 20))

    return json.dumps(file_map).encode("utf-8")

def unpack_folder(data: bytes, output_folder: str):
    file_map = json.loads(data.decode("utf-8"))
    total = len(file_map) or 1
    count = 0

    safe_set_status(f"Unpacking {total} files...")
    for rel_path, b64content in file_map.items():
        full_path = os.path.join(output_folder, rel_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)

        raw_bytes = base64.b64decode(b64content.encode("utf-8"))

        with open(full_path, "wb") as f:
            f.write(raw_bytes)

        count += 1
        safe_update_progress(60 + int((count / total) * 20))

# ==============================
# ENCRYPT WORKER (CHUNKED)
# ==============================

def encrypt_worker(pin):
    try:
        safe_update_progress(0)
        safe_set_eta("ETA: --:--:--")
        safe_set_status("Packing folder...")

        raw_data = pack_folder(FOLDER_TO_PACK)
        safe_set_status("Compressing data...")
        compressed = compress_data(raw_data)
        safe_update_progress(25)

        total_size = len(compressed)
        total_chunks = (total_size + CHUNK_SIZE - 1) // CHUNK_SIZE

        salt = token_bytes(16)
        key = derive_key_from_pin(pin, salt)

        safe_set_status(f"Encrypting {total_chunks} chunks...")
        start_time = time.time()

        chunks_meta = []
        encrypted_stream = bytearray()

        for i in range(total_chunks):
            start = i * CHUNK_SIZE
            end = min(start + CHUNK_SIZE, total_size)
            chunk = compressed[start:end]

            nonce, encrypted = encrypt_chunk(chunk, key)
            chunks_meta.append({
                "nonce": nonce.hex(),
                "length": len(encrypted)
            })
            encrypted_stream.extend(encrypted)

            done = i + 1
            progress = 25 + int((done / total_chunks) * 50)
            safe_update_progress(progress)

            elapsed = time.time() - start_time
            if done > 0:
                avg_per_chunk = elapsed / done
                remaining = total_chunks - done
                eta_seconds = int(avg_per_chunk * remaining)
                h = eta_seconds // 3600
                m = (eta_seconds % 3600) // 60
                s = eta_seconds % 60
                safe_set_eta(f"ETA: {h:02d}:{m:02d}:{s:02d}")

            safe_set_status(f"Encrypting chunk {done}/{total_chunks}...")

        metadata = {
            "salt": salt.hex(),
            "chunk_size": CHUNK_SIZE,
            "chunks": chunks_meta,
            "original_type": "folder",
            "original_name": os.path.basename(FOLDER_TO_PACK)
        }
        meta_bytes = json.dumps(metadata).encode("utf-8")

        safe_set_status("Writing encpack file...")
        with open(ENPACK_PATH, "wb") as out:
            out.write(len(meta_bytes).to_bytes(4, "big"))
            out.write(meta_bytes)
            out.write(encrypted_stream)

        if os.path.exists(FOLDER_TO_PACK):
            shutil.rmtree(FOLDER_TO_PACK)

        safe_update_progress(100)
        safe_set_eta("ETA: 00:00:00")
        safe_set_status("Done (encrypted).")
        gui_info("Done", f"Encrypted → {ENPACK_PATH}")

    except Exception as e:
        gui_error("Error", str(e))
        safe_set_status("Error during encryption.")
        safe_set_eta("ETA: --:--:--")
        safe_update_progress(0)

# ==============================
# DECRYPT WORKER (CHUNKED)
# ==============================

def decrypt_worker(pin):
    try:
        safe_update_progress(0)
        safe_set_eta("ETA: --:--:--")
        safe_set_status("Reading encpack...")

        with open(ENPACK_PATH, "rb") as f:
            meta_len = int.from_bytes(f.read(4), "big")
            meta_bytes = f.read(meta_len)
            metadata = json.loads(meta_bytes.decode("utf-8"))
            encrypted_stream = f.read()

        salt = bytes.fromhex(metadata["salt"])
        key = derive_key_from_pin(pin, salt)

        chunks_meta = metadata["chunks"]
        total_chunks = len(chunks_meta)

        safe_set_status(f"Decrypting {total_chunks} chunks...")
        start_time = time.time()

        compressed = bytearray()
        offset = 0

        for i, chunk_info in enumerate(chunks_meta):
            length = chunk_info["length"]
            nonce = bytes.fromhex(chunk_info["nonce"])

            encrypted = encrypted_stream[offset:offset + length]
            offset += length

            try:
                chunk = decrypt_chunk(nonce, encrypted, key)
            except Exception:
                gui_error("Incorrect PIN", "The PIN you entered is wrong.")
                safe_set_status("Incorrect PIN.")
                safe_set_eta("ETA: --:--:--")
                safe_update_progress(0)
                return

            compressed.extend(chunk)

            done = i + 1
            progress = 20 + int((done / total_chunks) * 40)
            safe_update_progress(progress)

            elapsed = time.time() - start_time
            if done > 0:
                avg_per_chunk = elapsed / done
                remaining = total_chunks - done
                eta_seconds = int(avg_per_chunk * remaining)
                h = eta_seconds // 3600
                m = (eta_seconds % 3600) // 60
                s = eta_seconds % 60
                safe_set_eta(f"ETA: {h:02d}:{m:02d}:{s:02d}")

            safe_set_status(f"Decrypting chunk {done}/{total_chunks}...")

        safe_set_status("Decompressing data...")
        raw_data = decompress_data(bytes(compressed))
        safe_update_progress(70)

        if os.path.exists(FOLDER_TO_PACK):
            shutil.rmtree(FOLDER_TO_PACK)
            gui_info("Folder Replaced", "The existing folder was replaced with the decrypted version.")

        safe_set_status("Unpacking folder...")
        unpack_folder(raw_data, FOLDER_TO_PACK)

        if os.path.exists(ENPACK_PATH):
            os.remove(ENPACK_PATH)

        safe_update_progress(100)
        safe_set_eta("ETA: 00:00:00")
        safe_set_status("Done (decrypted).")
        gui_info("Done", f"Decrypted → {FOLDER_TO_PACK}")

    except Exception as e:
        gui_error("Error", str(e))
        safe_set_status("Error during decryption.")
        safe_set_eta("ETA: --:--:--")
        safe_update_progress(0)

# ==============================
# MAIN LOGIC
# ==============================

def run_action():
    pin = simpledialog.askstring("PIN", "Enter PIN:", show="*")
    if pin is None:
        return

    if os.path.exists(ENPACK_PATH):
        threading.Thread(target=decrypt_worker, args=(pin,), daemon=True).start()
    elif os.path.isdir(FOLDER_TO_PACK):
        threading.Thread(target=encrypt_worker, args=(pin,), daemon=True).start()
    else:
        gui_error("Error", "Neither folder nor encpack exists.")

# ==============================
# GUI (Neon‑Cyan, Single RUN)
# ==============================

root = tk.Tk()
root.title("AES‑256 Chunked Encrypter")
root.geometry("420x260")
root.configure(bg="#0a0f14")

style = Style()
style.theme_use("clam")
style.configure("TProgressbar", troughcolor="#1a1f24", background="#00eaff")

btn = tk.Button(
    root,
    text="RUN",
    font=("Segoe UI", 20),
    fg="#00eaff",
    bg="#1a1f24",
    activebackground="#00eaff",
    activeforeground="#0a0f14",
    relief="flat",
    command=run_action
)
btn.pack(pady=20)

progress_bar = Progressbar(root, orient="horizontal", length=360, mode="determinate")
progress_bar.pack(pady=10)

status_label = tk.Label(root, text="Idle.", fg="#00eaff", bg="#0a0f14", font=("Segoe UI", 10))
status_label.pack(pady=5)

eta_label = tk.Label(root, text="ETA: --:--:--", fg="#00eaff", bg="#0a0f14", font=("Segoe UI", 10))
eta_label.pack(pady=5)

root.mainloop()
