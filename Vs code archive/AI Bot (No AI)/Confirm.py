import subprocess
import sys
import time

# Runs 'TestFiles.py' using the same Python interpreter

# This prints the prompt and waits for the user's answer
user_answer = input("Please Enter Password:")

# The program continues once they press Enter
print(f"{user_answer} Recived")
if user_answer == "Password":
    print("Access Granted")
    print("Sleeping for 1 second...")
    time.sleep(1)
    subprocess.run([sys.executable, "Open.py"])

else:
    print("Access Denied")
    time.sleep(0.5)
    print("Sleeping for 1 second...")
    time.sleep(1)
    subprocess.run([sys.executable, "Confirm.py"])