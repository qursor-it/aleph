import pathlib

stock = {}
adjust = 0
for n, line in enumerate(pathlib.Path("ledger.tsv").read_text().split("\n")[:-1], 1):
    if line == "" or line.startswith("#"):
        continue
    f = line.split("\t")
    op = f[0]
    arity = {"IN": 4, "OUT": 4, "COUNT": 4, "MOVE": 5}.get(op)
    if arity is None or len(f) != arity or any(x == "" for x in f[1:-1]):
        print(f"line {n}: malformed")
        continue
    q = f[-1]
    if not (q.isascii() and q.isdigit()) or (int(q) == 0 and op != "COUNT"):
        print(f"line {n}: malformed")
        continue
    qty = int(q)
    if op == "IN":
        key = (f[1], f[2])
        stock[key] = stock.get(key, 0) + qty
    elif op == "OUT":
        key = (f[1], f[2])
        if stock.get(key, 0) < qty:
            print(f"line {n}: rejected")
        else:
            stock[key] -= qty
    elif op == "MOVE":
        src, dst = (f[1], f[3]), (f[2], f[3])
        if f[1] == f[2] or stock.get(src, 0) < qty:
            print(f"line {n}: rejected")
        else:
            stock[src] -= qty
            stock[dst] = stock.get(dst, 0) + qty
    else:
        key = (f[1], f[2])
        adjust += qty - stock.get(key, 0)
        stock[key] = qty
print(f"adjustment={adjust}")
out = "".join(f"{l}\t{s}\t{q}\n" for (l, s), q in sorted(stock.items()) if q != 0)
pathlib.Path("stock.tsv").write_text(out)
