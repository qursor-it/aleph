import pathlib
import re
import sys

lo, hi, width = (int(a) for a in sys.argv[1:4])
k = (hi - lo + 1 + width - 1) // width
counts = [0] * k
below = above = invalid = 0
for line in pathlib.Path("values.txt").read_text().split("\n")[:-1]:
    if line == "":
        continue
    if not re.fullmatch(r"-?[0-9]+", line):
        invalid += 1
        continue
    v = int(line)
    if v < lo:
        below += 1
    elif v > hi:
        above += 1
    else:
        counts[(v - lo) // width] += 1

labels = [f"{lo + i * width}..{min(lo + (i + 1) * width - 1, hi)}" for i in range(k)]
pad = max(len(s) for s in labels)
peak = max(counts)
for label, c in zip(labels, counts):
    line = label.rjust(pad) + " |"
    if c:
        bar = max(1, (60 * c + peak) // (2 * peak))
        line += " " + "#" * bar
    print(f"{line} {c}")
print(f"below={below} above={above} invalid={invalid}")
