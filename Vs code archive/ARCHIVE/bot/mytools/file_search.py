import os

def run(folder):
    if not os.path.exists(folder):
        return "Folder not found."

    files = os.listdir(folder)
    return f"Found {len(files)} items:\n" + "\n".join(files)
