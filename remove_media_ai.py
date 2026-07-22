import shutil
import os

cache_dir = os.path.expanduser("~/.cache")

if os.path.exists(cache_dir):
    shutil.rmtree(cache_dir)
    print("Deleted .cache folder.")
else:
    print(".cache folder not found.")
