import re
import sys

m = re.fullmatch(r"B([0-8]*)/S([0-8]*)", sys.argv[1])
if not m:
    sys.exit(1)
born = {int(c) for c in m.group(1)}
survive = {int(c) for c in m.group(2)}
steps = int(sys.argv[2])

with open("grid.txt") as f:
    grid = [row for row in f.read().split("\n") if row]
h, w = len(grid), len(grid[0])


def step(g):
    out = []
    for r in range(h):
        row = []
        for c in range(w):
            n = sum(1 for dr in (-1, 0, 1) for dc in (-1, 0, 1)
                    if (dr or dc) and 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] == "#")
            alive = g[r][c] == "#"
            row.append("#" if (n in survive if alive else n in born) else ".")
        out.append("".join(row))
    return out


status = f"generation {steps}"
for g in range(1, steps + 1):
    nxt = step(grid)
    if nxt == grid:
        status = f"stable from generation {g - 1}"
        break
    grid = nxt

for row in grid:
    print(row)
print(status)
print(f"population {sum(row.count('#') for row in grid)}")
