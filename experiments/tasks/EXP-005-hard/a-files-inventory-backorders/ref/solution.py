def read_lines(path):
    with open(path) as f:
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def qty(s):
    return int(s) if s.isdigit() and int(s) > 0 else None


stock = {}
for line in read_lines("stock.txt"):
    if line:
        item, n = line.split()
        stock[item] = int(n)

queues = {}      # item -> list of (id, qty)
pending = {}     # id -> item
used_ids = set()


def drain(item):
    q = queues.get(item, [])
    while q and q[0][1] <= stock[item]:
        oid, n = q.pop(0)
        stock[item] -= n
        del pending[oid]
        print(f"fulfilled {oid}")


for no, line in enumerate(read_lines("events.txt"), 1):
    f = line.split()
    cmd = f[0] if f else ""
    if cmd == "order" and len(f) == 4 and qty(f[3]):
        oid, item, n = f[1], f[2], qty(f[3])
        if oid in used_ids:
            print(f"line {no}: duplicate {oid}")
            continue
        used_ids.add(oid)
        stock.setdefault(item, 0)
        q = queues.setdefault(item, [])
        if not q and stock[item] >= n:
            stock[item] -= n
            print(f"fulfilled {oid}")
        else:
            q.append((oid, n))
            pending[oid] = item
            print(f"backordered {oid}")
    elif cmd == "restock" and len(f) == 3 and qty(f[2]):
        item = f[1]
        stock[item] = stock.get(item, 0) + qty(f[2])
        print(f"restocked {item} {stock[item]}")
        drain(item)
    elif cmd == "cancel" and len(f) == 2:
        oid = f[1]
        if oid not in pending:
            print(f"cancel-failed {oid}")
            continue
        item = pending.pop(oid)
        queues[item] = [o for o in queues[item] if o[0] != oid]
        print(f"cancelled {oid}")
        drain(item)
    else:
        print(f"line {no}: malformed")

with open("stock_out.txt", "w") as out:
    out.write("".join(f"{i} {stock[i]}\n" for i in sorted(stock)))
with open("pending.txt", "w") as out:
    for item in sorted(queues):
        out.write("".join(f"{oid} {item} {n}\n" for oid, n in queues[item]))
