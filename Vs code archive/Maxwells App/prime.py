import numpy as np
import pandas as pd
import os
import kagglehub
import time
import sys
import random


# Kaggle boilerplate
for dirname, _, filenames in os.walk('/kaggle/input'):
    for filename in filenames:
        print(os.path.join(dirname, filename))


# -----------------------------
# FAST Miller–Rabin primality test
# -----------------------------
def is_prime(n: int) -> bool:
    if n < 2:
        return False
    # small primes
    small_primes = [2, 3, 5, 7, 11, 13, 17, 19, 23]
    if n in small_primes:
        return True
    # even numbers
    if n % 2 == 0:
        return False

    # write n-1 as d * 2^s
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1

    # Miller–Rabin test with deterministic bases for 64-bit,
    # but works probabilistically for huge numbers.
    # For 100-digit numbers, this is extremely accurate.
    test_bases = [random.randrange(2, n-2) for _ in range(40)]



    for a in test_bases:
        if a % n == 0:
            continue
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        skip_to_next_n = False
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                skip_to_next_n = True
                break
        if skip_to_next_n:
            continue
        return False

    return True


# -----------------------------
# Choose starting number
# -----------------------------
start_from = int("100" + "0" * 97)   # your 100-digit number starting with 100
testing_number = start_from

running = 1

# -----------------------------
# Main loop with live updating
# -----------------------------
while running == 1:
    # Live updating line
    sys.stdout.write(f"\rTesting: {testing_number}")
    sys.stdout.flush()

    # If prime, print permanently
    if is_prime(testing_number):
        print(f"\nPrime: {testing_number}")

    testing_number += 1
    time.sleep(0.01)   # 10 milliseconds
