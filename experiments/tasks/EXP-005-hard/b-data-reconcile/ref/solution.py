import pathlib

def load(path):
    occ = {}
    for line in pathlib.Path(path).read_text().splitlines()[1:]:
        ref, date, amount = line.split(",")
        occ.setdefault(ref, []).append((date, int(amount)))
    return occ

bank, book = load("bank.csv"), load("book.csv")
matched = 0
for ref in sorted(set(bank) | set(book)):
    a, b = bank.get(ref, []), book.get(ref, [])
    for k in range(max(len(a), len(b))):
        if k < len(a) and k < len(b):
            (da, xa), (db, xb) = a[k], b[k]
            if xa != xb:
                print(f"AMOUNT {ref} {xa} {xb}")
            if da != db:
                print(f"DATE {ref} {da} {db}")
            if xa == xb and da == db:
                matched += 1
        elif k < len(a):
            print(f"BANK_ONLY {ref} {a[k][0]} {a[k][1]}")
        else:
            print(f"BOOK_ONLY {ref} {b[k][0]} {b[k][1]}")
total = lambda occ: sum(x for v in occ.values() for _, x in v)
print(f"matched={matched}")
print(f"difference={total(bank) - total(book)}")
