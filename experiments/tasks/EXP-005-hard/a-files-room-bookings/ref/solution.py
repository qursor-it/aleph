import re

TIME = re.compile(r"([0-9]{2}):([0-9]{2})")


def minutes(s, allow_24):
    m = TIME.fullmatch(s)
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if allow_24 and h == 24 and mi == 0:
        return 1440
    return h * 60 + mi if h < 24 and mi < 60 else None


def fmt(t):
    return f"{t // 60:02d}:{t % 60:02d}"


with open("bookings.txt") as f:
    lines = f.read().split("\n")
if lines and lines[-1] == "":
    lines.pop()

rooms = {}
invalid = 0
for line in lines:
    parts = line.split()
    if len(parts) != 4:
        invalid += 1
        continue
    room, s, e, name = parts
    start, end = minutes(s, False), minutes(e, True)
    if start is None or end is None or start >= end:
        invalid += 1
        continue
    rooms.setdefault(room, []).append((start, end, name))

schedule = []
for room in sorted(rooms):
    books = rooms[room]
    for i in range(len(books)):
        for j in range(i + 1, len(books)):
            if books[i][0] < books[j][1] and books[j][0] < books[i][1]:
                print(f"conflict {room} {books[i][2]} {books[j][2]}")
    merged = []
    for start, end, _ in sorted(books):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    schedule.append(room + "".join(f" {fmt(a)}-{fmt(b)}" for a, b in merged) + "\n")

with open("schedule.txt", "w") as f:
    f.write("".join(schedule))
print(f"invalid {invalid}")
