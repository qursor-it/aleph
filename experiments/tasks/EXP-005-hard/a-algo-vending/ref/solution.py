def read_lines(path):
    with open(path) as f:
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


products = {}
for line in read_lines("products.txt"):
    if line:
        slot, name, price, qty = line.split()
        products[slot] = [name, int(price), int(qty)]
coins = {}
for line in read_lines("coins.txt"):
    if line:
        denom, count = line.split()
        coins[int(denom)] = int(count)


def make_change(amount):
    """Greedy, largest coin first, limited by stock; None if it cannot finish."""
    used = []
    for d in sorted(coins, reverse=True):
        take = min(amount // d, coins[d])
        used += [d] * take
        amount -= take * d
    return used if amount == 0 else None


def pay_out(amount):
    used = make_change(amount)
    if used is not None:
        for d in used:
            coins[d] -= 1
    return used


credit = 0
for no, line in enumerate(read_lines("events.txt"), 1):
    f = line.split(" ")
    if len(f) == 2 and f[0] == "insert" and f[1].isdigit():
        d = int(f[1])
        if d in coins:
            coins[d] += 1
            credit += d
            print(f"credit {credit}")
        else:
            print(f"rejected {f[1]}")
    elif len(f) == 2 and f[0] == "select":
        p = products.get(f[1])
        if p is None:
            print(f"unknown {f[1]}")
        elif p[2] == 0:
            print(f"sold out {f[1]}")
        elif credit < p[1]:
            print(f"need {p[1] - credit}")
        else:
            used = pay_out(credit - p[1])
            if used is None:
                print("no change")
            else:
                p[2] -= 1
                credit = 0
                print(f"vend {p[0]} change " + (" ".join(map(str, used)) or "none"))
    elif line == "cancel":
        if credit == 0:
            print("nothing")
        else:
            used = pay_out(credit)
            if used is None:
                print("no change")
            else:
                credit = 0
                print("return " + " ".join(map(str, used)))
    else:
        print(f"error line {no}")

print("stock " + " ".join(f"{d}:{coins[d]}" for d in sorted(coins)))
print(f"credit {credit}")
