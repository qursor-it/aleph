import pathlib
import re

def minutes(s):
    m = re.fullmatch(r"([0-9]{2}):([0-9]{2})", s)
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        return None
    return int(m[1]) * 60 + int(m[2])

def hhmm(t):
    return f"{t // 60:02d}:{t % 60:02d}"

rooms = {}
seen = set()
invalid = 0
for line in pathlib.Path("bookings.csv").read_text().splitlines()[1:]:
    f = line.split(",")
    if len(f) != 4 or not f[0] or not f[1] or f[0] in seen:
        invalid += 1
        continue
    start, end = minutes(f[2]), minutes(f[3])
    if start is None or end is None or end <= start:
        invalid += 1
        continue
    seen.add(f[0])
    rooms.setdefault(f[1], []).append((start, f[0], end))

for room in sorted(rooms):
    books = sorted(rooms[room])
    used, cur_s, cur_e = 0, None, None
    for s, _, e in books:
        if cur_e is None or s > cur_e:
            if cur_e is not None:
                used += cur_e - cur_s
            cur_s, cur_e = s, e
        else:
            cur_e = max(cur_e, e)
    used += cur_e - cur_s
    print(f"{room}: {len(books)} bookings, {used} minutes")
    pairs = []
    for i in range(len(books)):
        for j in range(i + 1, len(books)):
            (s1, id1, e1), (s2, id2, e2) = books[i], books[j]
            if s2 < e1 and s1 < e2:
                pairs.append((max(s1, s2), id1, id2, min(e1, e2)))
    for s, id1, id2, e in sorted(pairs):
        print(f"  {id1} {id2} {hhmm(s)}-{hhmm(e)}")
print(f"invalid={invalid}")
