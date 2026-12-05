import pathlib
import re
import sys

size = int(sys.argv[1]) * 60
TIME = re.compile(r"([0-9]{2}):([0-9]{2}):([0-9]{2})")
buckets = {}
invalid = 0
for line in pathlib.Path("events.csv").read_text().splitlines()[1:]:
    f = line.split(",")
    m = TIME.fullmatch(f[0]) if len(f) == 3 else None
    if (m is None or int(m[1]) > 23 or int(m[2]) > 59 or int(m[3]) > 59 or not f[1]
            or not re.fullmatch(r"[0-9]+", f[2])):
        invalid += 1
        continue
    t = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])
    b = buckets.setdefault(t // size * size, {})
    b[f[1]] = b.get(f[1], []) + [int(f[2])]

if buckets:
    for start in range(min(buckets), max(buckets) + 1, size):
        b = buckets.get(start, {})
        count = sum(len(v) for v in b.values())
        total = sum(sum(v) for v in b.values())
        top = min(b, key=lambda s: (-sum(b[s]), s)) if b else "-"
        print(f"{start // 3600:02d}:{start % 3600 // 60:02d} {count} {total} {top}")
print(f"invalid={invalid}")
