import pathlib
import sys

threshold = int(sys.argv[1])

def load(path):
    sums = {}
    for line in pathlib.Path(path).read_text().splitlines()[1:]:
        dept, cat, amount = line.split(",")
        sums[(dept, cat)] = sums.get((dept, cat), 0) + int(amount)
    return sums

def pct_and_flag(budget, actual):
    var = actual - budget
    if budget == 0:
        return "n/a", ("NEW" if actual != 0 else "")
    num, den = 100 * abs(var), abs(budget)
    p = (2 * num + den) // (2 * den)
    if (var < 0) != (budget < 0) and p != 0:
        p = -p
    return f"{p}%", ("OVER" if p > threshold else "")

budget, actual = load("budget.csv"), load("actual.csv")
rows = [["DEPT", "CATEGORY", "BUDGET", "ACTUAL", "VARIANCE", "PCT", "FLAG"]]
over = new = 0
for key in sorted(set(budget) | set(actual)):
    b, a = budget.get(key, 0), actual.get(key, 0)
    pct, flag = pct_and_flag(b, a)
    over += flag == "OVER"
    new += flag == "NEW"
    rows.append([key[0], key[1], str(b), str(a), str(a - b), pct, flag])
tb, ta = sum(budget.values()), sum(actual.values())
rows.append(["TOTAL", "", str(tb), str(ta), str(ta - tb), *pct_and_flag(tb, ta)])

widths = [max(len(r[i]) for r in rows) for i in range(7)]
out = []
for r in rows:
    cells = [c.rjust(w) if 2 <= i <= 5 else c.ljust(w) for i, (c, w) in enumerate(zip(r, widths))]
    out.append("  ".join(cells).rstrip(" ") + "\n")
pathlib.Path("variance.txt").write_text("".join(out))
print(f"over={over} new={new}")
