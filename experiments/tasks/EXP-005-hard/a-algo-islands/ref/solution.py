with open("map.txt") as f:
    rows = f.read().split("\n")
if rows and rows[-1] == "":
    rows.pop()
h = len(rows)
w = max((len(r) for r in rows), default=0)
grid = [r.ljust(w, ".") for r in rows]
STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def land(r, c):
    return 0 <= r < h and 0 <= c < w and grid[r][c] == "#"


def flood(r0, c0, kind, seen):
    stack = [(r0, c0)]
    seen.add((r0, c0))
    cells = []
    while stack:
        r, c = stack.pop()
        cells.append((r, c))
        for dr, dc in STEPS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < h and 0 <= nc < w and (nr, nc) not in seen and grid[nr][nc] == kind:
                seen.add((nr, nc))
                stack.append((nr, nc))
    return cells


seen = set()
islands = []
for r in range(h):
    for c in range(w):
        if grid[r][c] == "#" and (r, c) not in seen:
            cells = flood(r, c, "#", seen)
            perimeter = sum(1 for cr, cc in cells for dr, dc in STEPS if not land(cr + dr, cc + dc))
            islands.append((-len(cells), r, c, perimeter))

# water reachable from the border is open sea; the rest forms lakes
sea = set()
for r in range(h):
    for c in range(w):
        if (r in (0, h - 1) or c in (0, w - 1)) and grid[r][c] == "." and (r, c) not in sea:
            flood(r, c, ".", sea)
lakes = 0
for r in range(h):
    for c in range(w):
        if grid[r][c] == "." and (r, c) not in sea:
            flood(r, c, ".", sea)
            lakes += 1

print(f"islands {len(islands)}")
for size, r, c, perimeter in sorted(islands):
    print(f"{r + 1} {c + 1} {-size} {perimeter}")
print(f"lakes {lakes}")
