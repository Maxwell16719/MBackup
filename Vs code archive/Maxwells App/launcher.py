import subprocess
import sys
from tkinter import Tk, Button

PYTHON = r"C:\Users\helen\AppData\Local\Programs\Python\Python311\python.exe"

def run_script(path):
    root.destroy()
    subprocess.Popen([PYTHON, path], creationflags=subprocess.CREATE_NEW_CONSOLE)
# ---- GUI Setup ----
root = Tk()
root.title("Maxwell's Launcher")
root.geometry("600x450")

# ---- Buttons ----
Button(root, text="Run Background Remover", font=("Arial", 16),
       command=lambda: run_script("Removebg.exe")).pack(pady=20)

Button(root, text="Run PDF", font=("Arial", 16),
       command=lambda: run_script("Pdf.exe")).pack(pady=20)

Button(root, text="Run S", font=("Arial", 16),
       command=lambda: run_script("Shutdown.exe")).pack(pady=20)
Button(root, text="Run two", font=("Arial", 16),
       command=lambda: run_script("C:/Users/helen/OneDrive/Documents/VS Code/Maxwells App/remove_bg_gui.py")).pack(pady=20)

root.mainloop()
