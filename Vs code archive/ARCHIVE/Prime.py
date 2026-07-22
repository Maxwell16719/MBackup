import math

def willans_prime(n):
    total = 0
    for i in range(1, 2**n + 1):
        S = 0
        for j in range(1, i + 1):
            c = math.cos(math.pi * ((math.factorial(j - 1) + 1) / j))
            S += math.floor(c * c)

        if S == 0:
            term = 0
        else:
            term = math.floor((n / S) ** (1 / n))

        total += term

    return 1 + total

# --- RUN FOREVER ---
n = 1
while True:
    print(f"Prime #{n} =", willans_prime(n))
    n += 1
