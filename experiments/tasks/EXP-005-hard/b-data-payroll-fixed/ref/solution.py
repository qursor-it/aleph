import pathlib

def money(c):
    return f"{c // 100}.{c % 100:02d}"

def digits(s):
    return all("0" <= ch <= "9" for ch in s)

skipped = 0
seen = set()
depts = {}
for line in pathlib.Path("timesheet.txt").read_text().split("\n")[:-1]:
    if len(line) != 40:
        skipped += 1
        continue
    eid, name, dept = line[0:6].rstrip(" "), line[6:26].rstrip(" "), line[26:29]
    rate, minutes = line[29:35], line[35:40]
    if (not eid or " " in eid or not name or not all("A" <= ch <= "Z" for ch in dept)
            or not digits(rate) or not digits(minutes) or eid in seen):
        skipped += 1
        continue
    seen.add(eid)
    rate, minutes = int(rate), int(minutes)
    reg, ot = min(minutes, 2400), max(minutes - 2400, 0)
    num = reg * rate * 2 + ot * rate * 3
    pay = (2 * num + 120) // 240
    depts.setdefault(dept, []).append((eid, name, pay))

grand = 0
for dept in sorted(depts):
    print(f"DEPT {dept}")
    rows = sorted(depts[dept], key=lambda r: (-r[2], r[0]))
    for eid, name, pay in rows:
        print(f"  {eid:<6} {name:<20} {money(pay):>12}")
    sub = sum(r[2] for r in rows)
    grand += sub
    print(f"  {'subtotal':<27} {money(sub):>12}")
print(f"{'TOTAL':<29} {money(grand):>12}")
print(f"skipped={skipped}")
