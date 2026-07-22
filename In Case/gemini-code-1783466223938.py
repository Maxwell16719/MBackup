import multiprocessing
import time
import hashlib
import sys

def stress_cpu_and_memory(memory_gb=4):
    """
    Stresses the primary CPU core and allocates memory.
    Runs indefinitely until interrupted.
    """
    print(f"📦 Allocating ~{memory_gb} GB of memory...")
    
    # --- MEMORY CONSUMPTION ---
    try:
        dummy_data = bytearray(int(memory_gb * 1024 * 1024 * 1024))
        print(f"✅ Memory allocated successfully.")
    except MemoryError:
        print(f"❌ Error: Not enough free RAM to allocate {memory_gb} GB. Try lowering the limit.")
        return

    # --- CPU CONSUMPTION ---
    print("⚡ Spiking CPU usage across all cores... Press Ctrl+C to stop!")
    
    data = b"stress_test"
    while True:
        # Loop infinitely doing complex bitwise math
        data = hashlib.sha256(data).digest()

def CPU_worker():
    """Worker function for secondary CPU cores (runs indefinitely)."""
    data = b"stress_test"
    while True:
        data = hashlib.sha256(data).digest()

if __name__ == "__main__":
    # Settings
    RAM_TO_USE_GB = 4   # Gigabytes of RAM to temporarily hog

    # Get the number of available CPU cores
    cores = multiprocessing.cpu_count()

    # Spawn processes to max out all other CPU cores
    processes = []
    for _ in range(cores - 1):
        p = multiprocessing.Process(target=CPU_worker)
        # Setting daemon=True ensures these subprocesses die if the main script dies unexpectedly
        p.daemon = True 
        p.start()
        processes.append(p)

    try:
        # Run the main function (handles memory allocation + 1 CPU core)
        stress_cpu_and_memory(memory_gb=RAM_TO_USE_GB)
        
    except KeyboardInterrupt:
        print("\n🛑 Ctrl+C detected! Initializing shutdown...")
    finally:
        print("🧹 Terminating background CPU workers...")
        for p in processes:
            p.terminate()
            p.join()
        print("🏁 System resources released. Done!")
        sys.exit(0)