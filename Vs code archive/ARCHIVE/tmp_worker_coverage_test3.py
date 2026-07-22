import string

rest = ['~','`','!','@','#','$','%','^','&','*','(',')','-','_','=','+','[','{',']','}','\\','|',';',':',"'",'"',',','<','.','>','/','?']
alphabet = string.ascii_letters + string.digits + ''.join(rest)
workerCount = 8
coverage = set()
for workerIndex in range(workerCount):
    prefixes = list(range(workerIndex, len(alphabet), workerCount))
    for length in range(1, 5):
        if length == 1:
            for pi in prefixes:
                coverage.add(alphabet[pi])
            continue
        suffix = [0] * (length - 1)
        for pi in prefixes:
            while True:
                combo = alphabet[pi] + ''.join(alphabet[i] for i in suffix)
                coverage.add(combo)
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
expected = sum(len(alphabet) ** length for length in range(1, 5))
print('expected', expected, 'covered', len(coverage), 'unique eq', expected == len(coverage))
print('sample 1234 in coverage', '1234' in coverage)
