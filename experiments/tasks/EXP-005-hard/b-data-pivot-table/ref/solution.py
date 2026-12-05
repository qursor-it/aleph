import pathlib
import re
import sys

row_f, col_f, val_f = sys.argv[1:4]
lines = pathlib.Path("sales.csv").read_text().split("\n")[:-1]
header = lines[0].split(",")
if any(f not in header for f in (row_f, col_f, val_f)):
    sys.exit(1)
ri, ci, vi = header.index(row_f), header.index(col_f), header.index(val_f)
INT = re.compile(r"-?[0-9]+")

cells = {}
skipped = 0
for line in lines[1:]:
    f = line.split(",")
    if len(f) != len(header) or not INT.fullmatch(f[vi]):
        skipped += 1
        continue
    key = (f[ri], f[ci])
    cells[key] = cells.get(key, 0) + int(f[vi])

def order(keys):
    keys = set(keys)
    if all(INT.fullmatch(k) for k in keys):
        return sorted(keys, key=lambda k: (int(k), k))
    return sorted(keys)

rows = order(r for r, _ in cells)
cols = order(c for _, c in cells)
out = [",".join([row_f, *cols, "TOTAL"])]
for r in rows:
    vals = [str(cells[(r, c)]) if (r, c) in cells else "" for c in cols]
    out.append(",".join([r, *vals, str(sum(v for (rr, _), v in cells.items() if rr == r))]))
col_tot = [str(sum(v for (_, cc), v in cells.items() if cc == c)) for c in cols]
out.append(",".join(["TOTAL", *col_tot, str(sum(cells.values()))]))
pathlib.Path("pivot.csv").write_text("\n".join(out) + "\n")
print(f"skipped={skipped}")
