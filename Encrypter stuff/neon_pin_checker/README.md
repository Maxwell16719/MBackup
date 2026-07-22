# Neon PIN Checker (Terminal)

A Python terminal project that mirrors the `.encpack` brute-force PIN checker from the HTML version.

## Features

- Prompts the user for the `.encpack` file path
- Prompts for charset selection: digits, alphanumeric, or full keyboard
- Prompts for maximum PIN length
- Prompts for an optional starting combination
- Attempts to decrypt the first `.encpack` chunk until a valid PIN is found

## Requirements

- Python 3.9+
- `cryptography` package

## Install

```bash
python -m pip install -r requirements.txt
```

## Usage

```bash
python main.py
```

Then follow the prompts in the terminal.

## Notes

This tool uses the same key derivation logic as the HTML version: the PIN is repeated until a 32-byte raw key is produced, then sliced to 32 bytes.
