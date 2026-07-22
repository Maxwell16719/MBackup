import subprocess
import sys
import time

print("Runing TestFiles.py...")

time.sleep(0.5)

print("Ability to Run Other Files, Confirmed")

time.sleep(0.5)

print("Sleeping for 1 second...")

time.sleep(1)

# Runs 'TestFiles.py' using the same Python interpreter
subprocess.run([sys.executable, "Confirm.py"])