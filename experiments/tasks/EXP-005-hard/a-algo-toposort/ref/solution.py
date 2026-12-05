import heapq
import re
import sys

NAME = re.compile(r"[A-Za-z0-9_-]+")
deps = {}
with open("deps.txt") as f:
    for line in f.read().split("\n"):
        if line.strip(" ") == "":
            continue
        if ":" not in line:
            sys.exit(1)
        task, rest = line.split(":", 1)
        task = task.strip(" ")
        names = rest.split()
        if not NAME.fullmatch(task) or not all(NAME.fullmatch(d) for d in names):
            sys.exit(1)
        deps.setdefault(task, set()).update(names)
        for d in names:
            deps.setdefault(d, set())

waiting = {t: len(ds) for t, ds in deps.items()}
users = {t: [] for t in deps}
for t, ds in deps.items():
    for d in ds:
        users[d].append(t)

ready = [t for t, n in waiting.items() if n == 0]
heapq.heapify(ready)
order = []
while ready:
    t = heapq.heappop(ready)
    order.append(t)
    for u in users[t]:
        waiting[u] -= 1
        if waiting[u] == 0:
            heapq.heappush(ready, u)

for t in order:
    print(t)
if len(order) < len(deps):
    print("cycle: " + " ".join(sorted(t for t in deps if t not in set(order))))
