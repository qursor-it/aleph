import pathlib

weights = {}
for line in pathlib.Path("weights.csv").read_text().splitlines()[1:]:
    c, w = line.split(",")
    weights[c] = int(w)

best = {}
ignored = 0
for line in pathlib.Path("scores.csv").read_text().splitlines()[1:]:
    f = line.split(",")
    if (len(f) != 3 or not f[0] or f[1] not in weights or not (f[2].isascii() and f[2].isdigit())
            or int(f[2]) > 100):
        ignored += 1
        continue
    per = best.setdefault(f[0], {})
    per[f[1]] = max(per.get(f[1], 0), int(f[2]))

total_w = sum(weights.values())
avg = {}
for student, per in best.items():
    num = sum(w * per.get(c, 0) for c, w in weights.items())
    avg[student] = (2 * num + total_w) // (2 * total_w)

def grade(a):
    for limit, g in ((90, "A"), (80, "B"), (70, "C"), (60, "D")):
        if a >= limit:
            return g
    return "F"

order = sorted(avg, key=lambda s: (-avg[s], s))
lines = ["rank,student,average,grade"]
for i, s in enumerate(order):
    rank = sum(1 for t in avg.values() if t > avg[s]) + 1
    lines.append(f"{rank},{s},{avg[s]},{grade(avg[s])}")
pathlib.Path("report.csv").write_text("\n".join(lines) + "\n")
print(f"students={len(avg)} ignored={ignored}")
