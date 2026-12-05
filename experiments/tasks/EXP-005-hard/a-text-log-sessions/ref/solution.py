import sys

gap = int(sys.argv[1])
events = {}
malformed = 0
with open("events.log") as f:
    lines = f.read().split("\n")
if lines and lines[-1] == "":
    lines.pop()
for line in lines:
    parts = line.split()
    if (len(parts) != 3 or not parts[0].isdigit()
            or parts[2] not in ("login", "view", "logout")):
        malformed += 1
        continue
    events.setdefault(parts[1], []).append((int(parts[0]), parts[2]))

for user in sorted(events):
    evs = sorted(events[user], key=lambda e: e[0])  # stable: ties keep file order
    sessions = []
    start = prev = None
    prev_action = None
    for t, action in evs:
        if start is not None and (prev_action == "logout" or t - prev > gap):
            sessions.append(prev - start)
            start = None
        if start is None:
            start = t
        prev, prev_action = t, action
    sessions.append(prev - start)
    print(f"{user} {len(sessions)} {sum(sessions)} {max(sessions)}")
print(f"malformed {malformed}")
