import pathlib

def fmt(cents):
    sign = "-" if cents < 0 else ""
    a = abs(cents)
    return f"{sign}{a // 100}.{a % 100:02d}"

region_of = {}
for line in pathlib.Path("customers.csv").read_text().splitlines()[1:]:
    cid, _name, region = line.split(",")
    region_of[cid] = region

seen = set()
malformed = duplicates = 0
count = {}
net = {}
for line in pathlib.Path("orders.csv").read_text().splitlines()[1:]:
    f = line.split(",")
    if (len(f) != 4 or not f[0] or not f[1] or not (f[2].isascii() and f[2].isdigit())
            or f[3] not in ("paid", "refunded", "cancelled")):
        malformed += 1
        continue
    oid, cid, amount, status = f
    if oid in seen:
        duplicates += 1
        continue
    seen.add(oid)
    if status == "cancelled":
        continue
    region = region_of.get(cid, "UNKNOWN")
    sign = 1 if status == "paid" else -1
    net[region] = net.get(region, 0) + sign * int(amount)
    count[region] = count.get(region, 0) + 1

for region in sorted(count, key=lambda r: (-net[r], r)):
    print(f"{region},{count[region]},{fmt(net[region])}")
print(f"malformed={malformed}")
print(f"duplicates={duplicates}")
