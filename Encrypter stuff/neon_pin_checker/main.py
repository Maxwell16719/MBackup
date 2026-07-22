import itertools
import os
import sys
import time
from typing import Dict, List

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

FULL_ALPHABET = (
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "abcdefghijklmnopqrstuvwxyz"
    "0123456789"
    "~`!@#$%^&*()-_=+[{]}\\|;:'\",<.>/?"
)
ALPHANUMERIC_ALPHABET = (
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "abcdefghijklmnopqrstuvwxyz"
    "0123456789"
)
UPPERCASE_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LOWERCASE_ALPHABET = "abcdefghijklmnopqrstuvwxyz"
LETTERS_ALPHABET = UPPERCASE_ALPHABET + LOWERCASE_ALPHABET
DIGITS_ALPHABET = "0123456789"


def derive_key(pin: str) -> bytes:
    raw = pin.encode("utf-8")
    while len(raw) < 32:
        raw += pin.encode("utf-8")
    return raw[:32]


def read_line_safe(data: bytes, offset: int) -> tuple[str, int]:
    if offset >= len(data):
        raise ValueError("Unexpected EOF while reading line")

    end = data.find(b"\n", offset)
    if end == -1:
        raise ValueError("Missing line terminator")

    line = data[offset:end].decode("utf-8", errors="replace")
    return line, end + 1


def parse_encpack(path: str) -> Dict[str, List[Dict[str, bytes]]]:
    with open(path, "rb") as f:
        data = f.read()

    offset = 0
    files = []
    folder_name = None

    while offset < len(data):
        line, offset = read_line_safe(data, offset)

        if line.startswith("FOLDER:"):
            folder_name = line[7:].strip()
            continue

        if not line.startswith("FILE:"):
            raise ValueError(f"Unexpected header line: {line}")

        file_path = line[5:].strip()
        chunks = []

        while True:
            peek_end = data.find(b"\n", offset)
            if peek_end == -1:
                raise ValueError("Missing END_FILE marker")

            peek_line = data[offset:peek_end].decode("utf-8", errors="replace")
            if peek_line == "END_FILE":
                _, offset = read_line_safe(data, offset)
                break

            if offset + 12 > len(data):
                raise ValueError("Corrupted file: Missing IV")
            iv = data[offset:offset + 12]
            offset += 12

            if offset + 4 > len(data):
                raise ValueError("Corrupted file: Missing length header")
            length = int.from_bytes(data[offset:offset + 4], "little")
            offset += 4

            if offset + length > len(data):
                raise ValueError("Corrupted file: Encrypted chunk length mismatch")
            encrypted = data[offset:offset + length]
            offset += length

            chunks.append({"iv": iv, "encrypted": encrypted})

        files.append({"path": file_path, "chunks": chunks})

    return {"folder_name": folder_name, "files": files}


def try_decrypt_one_chunk(parsed: Dict[str, List[Dict[str, bytes]]], key: bytes) -> bool:
    if not parsed["files"]:
        raise ValueError("No files found in .encpack")

    first_file = parsed["files"][0]
    if not first_file["chunks"]:
        raise ValueError("No chunks found in first file")

    chunk = first_file["chunks"][0]
    aesgcm = AESGCM(key)
    try:
        aesgcm.decrypt(chunk["iv"], chunk["encrypted"], None)
        return True
    except Exception:
        return False


def is_valid_start_combo(start_combo: str, alphabet: str, pattern: str) -> bool:
    if not start_combo:
        return True

    if pattern == "first_cap":
        if not start_combo[0].isupper():
            return False
        remainder = start_combo[1:]
        return remainder == "" or remainder.islower()

    return all(ch in alphabet for ch in start_combo)


def combo_generator(
    alphabet: str,
    max_length: int,
    start_combo: str = "",
    descending: bool = False,
    pattern: str = "normal",
):
    start_combo = start_combo or ""
    if start_combo and len(start_combo) > max_length:
        raise ValueError("Start combo length exceeds max length")

    if pattern == "first_cap" and start_combo:
        if not is_valid_start_combo(start_combo, alphabet, pattern):
            raise ValueError("Invalid start combination for first-cap format")

    lengths = range(max_length, 0, -1) if descending else range(1, max_length + 1)

    def iter_normal(length: int):
        base = len(alphabet)
        for indices in itertools.product(range(base), repeat=length):
            yield "".join(alphabet[i] for i in indices)

    def iter_first_cap(length: int):
        if length == 1:
            for ch in UPPERCASE_ALPHABET:
                yield ch
            return

        for first in UPPERCASE_ALPHABET:
            for rest in itertools.product(LOWERCASE_ALPHABET, repeat=length - 1):
                yield first + "".join(rest)

    for length in lengths:
        if start_combo:
            if descending and length > len(start_combo):
                continue
            if not descending and length < len(start_combo):
                continue

        iterator = iter_first_cap if pattern == "first_cap" else iter_normal

        for combo in iterator(length):
            if start_combo and len(combo) == len(start_combo) and combo < start_combo:
                continue
            yield combo


def choose_charset() -> tuple[str, str]:
    print("Choose character set:")
    print("  1) Digits only")
    print("  2) Letters only (upper/lower)")
    print("  3) Letters + digits")
    print("  4) Full keyboard")
    print("  5) First letter capitalized, rest lowercase")

    while True:
        choice = input("> ").strip()
        if choice == "1":
            return DIGITS_ALPHABET, "normal"
        if choice == "2":
            return LETTERS_ALPHABET, "normal"
        if choice == "3":
            return ALPHANUMERIC_ALPHABET, "normal"
        if choice == "4":
            return FULL_ALPHABET, "normal"
        if choice == "5":
            return LETTERS_ALPHABET, "first_cap"
        print("Enter 1, 2, 3, 4, or 5.")


def choose_length_order() -> bool:
    print("Choose search order:")
    print("  1) 1 to max")
    print("  2) max to 1")

    while True:
        choice = input("> ").strip()
        if choice == "1":
            return False
        if choice == "2":
            return True
        print("Enter 1 or 2.")


def prompt_nonempty(prompt: str) -> str:
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("Value cannot be empty.")


def main():
    print("NEON PIN CHECKER — Terminal Brute Force")
    print("This tool reads a .encpack file and tries PINs until the first chunk decrypts.")
    print()

    encpack_path = prompt_nonempty("Enter path to .encpack file: ")
    if not os.path.isfile(encpack_path):
        print(f"File not found: {encpack_path}")
        sys.exit(1)

    alphabet, pattern = choose_charset()

    while True:
        raw_length = input("Max PIN length (1-35): ").strip()
        if not raw_length.isdigit():
            print("Please enter a positive integer.")
            continue
        max_length = int(raw_length)
        if 1 <= max_length <= 35:
            break
        print("Max length must be between 1 and 35.")

    descending = choose_length_order()

    start_combo = input("Start from combination (optional): ").strip()
    if start_combo and not is_valid_start_combo(start_combo, alphabet, pattern):
        print("Invalid start combination for the selected character set or pattern.")
        sys.exit(1)

    print("\nReading .encpack file...")
    parsed = parse_encpack(encpack_path)
    print(f"Parsed .encpack with {len(parsed['files'])} file(s).")

    print("\nStarting brute force. Press Ctrl+C to stop.")
    attempts = 0
    start_time = time.time()
    last_log = start_time
    try:
        for pin in combo_generator(alphabet, max_length, start_combo, descending, pattern):
            attempts += 1
            if attempts % 5000 == 0:
                elapsed = time.time() - start_time
                print(
                    f"Tried {attempts} combos, last tried: {pin}, elapsed: {elapsed:.1f}s",
                    end="\r",
                    flush=True,
                )

            key = derive_key(pin)
            if try_decrypt_one_chunk(parsed, key):
                elapsed = time.time() - start_time
                print()
                print(f"✅ Found PIN: {pin}")
                print(f"Attempts: {attempts}")
                print(f"Elapsed: {elapsed:.1f}s")
                return

        elapsed = time.time() - start_time
        print()
        print("❌ Brute force finished without finding a valid PIN.")
        print(f"Attempts: {attempts}")
        print(f"Elapsed: {elapsed:.1f}s")
    except KeyboardInterrupt:
        elapsed = time.time() - start_time
        print()
        print("⏹️ Brute force stopped by user.")
        print(f"Last attempt: {attempts}")
        print(f"Elapsed: {elapsed:.1f}s")


if __name__ == "__main__":
    main()
