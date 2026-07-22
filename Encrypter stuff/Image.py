import os
import json
import zstandard as zstd
from tqdm import tqdm
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.backends import default_backend
from secrets import token_bytes

# -----------------------------
# Utility Functions
# -----------------------------

def derive_key_from_pin(pin: str, salt: bytes) -> bytes:
    kdf = Scrypt(
        salt=salt,
        length=32,
        n=2**14,
        r=8,
        p=1,
        backend=default_backend()
    )
    return kdf.derive(pin.encode())


def compress_data(data: bytes) -> bytes:
    compressor = zstd.ZstdCompressor(level=10)
    return compressor.compress(data)


def decompress_data(data: bytes) -> bytes:
    decompressor = zstd.ZstdDecompressor()
    return decompressor.decompress(data)


def encrypt_data(data: bytes, key: bytes) -> tuple:
    aesgcm = AESGCM(key)
    nonce = token_bytes(12)
    encrypted = aesgcm.encrypt(nonce, data, None)
    return nonce, encrypted


def decrypt_data(nonce: bytes, encrypted: bytes, key: bytes) -> bytes:
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, encrypted, None)


# -----------------------------
# Folder Packing
# -----------------------------

def pack_folder(folder_path: str) -> bytes:
    file_map = {}

    for root, _, files in os.walk(folder_path):
        for f in files:
            full_path = os.path.join(root, f)
            rel_path = os.path.relpath(full_path, folder_path)

            with open(full_path, "rb") as file:
                file_map[rel_path] = file.read()

    return json.dumps(file_map).encode()


def unpack_folder(data: bytes, output_folder: str):
    file_map = json.loads(data.decode())

    for rel_path, content in file_map.items():
        full_path = os.path.join(output_folder, rel_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)

        with open(full_path, "wb") as f:
            f.write(content)


# -----------------------------
# ENCRYPT
# -----------------------------

def encrypt_file_or_folder(path: str, mode: str):
    if os.path.isdir(path):
        raw_data = pack_folder(path)
    else:
        with open(path, "rb") as f:
            raw_data = f.read()

    compressed = compress_data(raw_data)

    if mode == "pin":
        pin = input("Enter PIN: ")
        salt = token_bytes(16)
        key = derive_key_from_pin(pin, salt)
        key_mode = "pin"
    else:
        key = token_bytes(32)
        salt = b""
        key_mode = "random"

    nonce, encrypted = encrypt_data(compressed, key)

    metadata = {
        "key_mode": key_mode,
        "salt": salt.hex(),
        "nonce": nonce.hex(),
        "original_type": "folder" if os.path.isdir(path) else "file",
        "original_name": os.path.basename(path)
    }

    out_name = os.path.basename(path) + ".encpack"

    with open(out_name, "wb") as out:
        meta_bytes = json.dumps(metadata).encode()
        out.write(len(meta_bytes).to_bytes(4, "big"))
        out.write(meta_bytes)
        out.write(encrypted)

    print(f"\nEncrypted → {out_name}")

    if mode == "random":
        print(f"Your decryption key:\n{key.hex()}")


# -----------------------------
# DECRYPT
# -----------------------------

def decrypt_encpack(path: str):
    with open(path, "rb") as f:
        meta_len = int.from_bytes(f.read(4), "big")
        metadata = json.loads(f.read(meta_len).decode())
        encrypted = f.read()

    salt = bytes.fromhex(metadata["salt"])
    nonce = bytes.fromhex(metadata["nonce"])

    if metadata["key_mode"] == "pin":
        pin = input("Enter PIN: ")
        key = derive_key_from_pin(pin, salt)
    else:
        key_hex = input("Enter decryption key: ")
        key = bytes.fromhex(key_hex)

    compressed = decrypt_data(nonce, encrypted, key)
    raw_data = decompress_data(compressed)

    if metadata["original_type"] == "file":
        out_name = metadata["original_name"]
        with open(out_name, "wb") as f:
            f.write(raw_data)
        print(f"Decrypted → {out_name}")

    else:
        out_folder = metadata["original_name"] + "_decrypted"
        unpack_folder(raw_data, out_folder)
        print(f"Decrypted folder → {out_folder}")


# -----------------------------
# MAIN MENU
# -----------------------------

def main():
    print("1) Encrypt")
    print("2) Decrypt")
    choice = input("> ")

    if choice == "1":
        path = input("File or folder to encrypt: ")
        print("Choose mode:")
        print("1) PIN-based")
        print("2) Random key")
        m = input("> ")

        mode = "pin" if m == "1" else "random"
        encrypt_file_or_folder(path, mode)

    elif choice == "2":
        path = input("Path to .encpack: ")
        decrypt_encpack(path)


if __name__ == "__main__":
    main()
