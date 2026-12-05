import sys

cap = int(sys.argv[1])
items = []
with open("items.txt") as f:
    for line in f.read().split("\n"):
        if line.strip():
            name, w, v = line.split()
            items.append((name, int(w), int(v)))

n = len(items)
NONE = -1
# best[i][c]: max value using items i.. with total weight exactly c (NONE if impossible)
best = [[NONE] * (cap + 1) for _ in range(n + 1)]
best[n][0] = 0
for i in range(n - 1, -1, -1):
    _, w, v = items[i]
    for c in range(cap + 1):
        b = best[i + 1][c]
        if c >= w and best[i + 1][c - w] != NONE:
            b = max(b, best[i + 1][c - w] + v)
        best[i][c] = b

value = max(best[0])
weight = best[0].index(value)
chosen = []
need_v, need_w = value, weight
for i, (name, w, v) in enumerate(items):
    if w <= need_w and best[i + 1][need_w - w] == need_v - v:
        chosen.append(name)
        need_v -= v
        need_w -= w
print(f"value {value} weight {weight}")
for name in chosen:
    print(name)
