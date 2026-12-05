import pathlib
import sys

n = int(sys.argv[1])
totals = {}
ignored = 0
for line in pathlib.Path("sales.tsv").read_text().splitlines()[1:]:
    f = line.split("\t")
    if len(f) != 3 or not f[0] or not f[1] or not (f[2].isascii() and f[2].isdigit()):
        ignored += 1
        continue
    cat = totals.setdefault(f[0], {})
    cat[f[1]] = cat.get(f[1], 0) + int(f[2])

for category in sorted(totals):
    items = {k: v for k, v in totals[category].items() if v > 0}
    if not items:
        continue
    print(f"== {category} ==")
    cat_total = sum(items.values())
    for item in sorted(items, key=lambda i: (-items[i], i)):
        rank = 1 + sum(1 for v in items.values() if v > items[item])
        if rank <= n:
            share = (200 * items[item] + cat_total) // (2 * cat_total)
            print(f"{rank}. {item} {items[item]} {share}%")
print(f"ignored={ignored}")
