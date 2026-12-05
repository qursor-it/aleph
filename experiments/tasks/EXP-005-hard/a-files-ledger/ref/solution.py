import re

MONEY = re.compile(r"([0-9]+)\.([0-9]{2})")


def parse_money(s):
    m = MONEY.fullmatch(s)
    return int(m.group(1)) * 100 + int(m.group(2)) if m else None


def fmt(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def read_lines(path):
    with open(path) as f:
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


balances = {}
for line in read_lines("accounts.txt"):
    if line:
        ident, amount = line.split()
        balances[ident] = parse_money(amount)

ARITY = {"deposit": 3, "withdraw": 3, "transfer": 4}
rejected = []
applied = 0
for no, line in enumerate(read_lines("transactions.txt"), 1):
    f = line.split(" ")
    amount = parse_money(f[-1]) if len(f) == ARITY.get(f[0]) else None
    if not amount:
        rejected.append(f"{no} malformed")
        continue
    accounts = f[1:-1]
    if any(a not in balances for a in accounts):
        rejected.append(f"{no} unknown-account")
        continue
    if f[0] == "transfer" and accounts[0] == accounts[1]:
        rejected.append(f"{no} same-account")
        continue
    if f[0] != "deposit" and balances[accounts[0]] < amount:
        rejected.append(f"{no} insufficient-funds")
        continue
    if f[0] == "deposit":
        balances[accounts[0]] += amount
    else:
        balances[accounts[0]] -= amount
        if f[0] == "transfer":
            balances[accounts[1]] += amount
    applied += 1

with open("balances.txt", "w") as out:
    out.write("".join(f"{a} {fmt(balances[a])}\n" for a in sorted(balances)))
with open("rejected.txt", "w") as out:
    out.write("".join(r + "\n" for r in rejected))
print(f"applied {applied} rejected {len(rejected)}")
print(f"total {fmt(sum(balances.values()))}")
