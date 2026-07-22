#Use this to start everything

import time
import subprocess
import sys

print("Running Start.py...")

time.sleep(0.5)

print("Sleeping for 1 second...")

time.sleep(1)

# Runs 'TestFiles.py' using the same Python interpreter
subprocess.run([sys.executable, "TestFiles.py"])
