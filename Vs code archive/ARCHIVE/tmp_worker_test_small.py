alphabet = 'abc0'
workerCount = 2
maxLength = 3

# Simulate worker generation
all_combos = set()
for length in range(1, maxLength + 1):
    if length == 1:
        for c in alphabet:
            all_combos.add(c)
    else:
        from itertools import product
        for tup in product(alphabet, repeat=length):
            all_combos.add(''.join(tup))

worker_combos = set()
for workerIndex in range(workerCount):
    prefixes = list(range(workerIndex, len(alphabet), workerCount))
    for length in range(1, maxLength + 1):
        if length == 1:
            for pi in prefixes:
                worker_combos.add(alphabet[pi])
            continue
        suffix = [0] * (length - 1)
        for pi in prefixes:
            while True:
                combo = alphabet[pi] + ''.join(alphabet[i] for i in suffix)
                worker_combos.add(combo)
                pos = len(suffix) - 1
                while pos >= 0:
                    if suffix[pos] + 1 < len(alphabet):
                        suffix[pos] += 1
                        break
                    suffix[pos] = 0
                    pos -= 1
                else:
                    break
            suffix = [0] * (length - 1)

print('all combos', len(all_combos), sorted(all_combos))
print('worker combos', len(worker_combos), sorted(worker_combos))
print('equal', all_combos == worker_combos)
print('missing', sorted(all_combos - worker_combos))
