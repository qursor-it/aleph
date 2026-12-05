with open("accounts.txt") as f:
    accounts = [line.split() for line in f.read().split("\n") if line.split()]

parent = list(range(len(accounts)))


def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


owner = {}
for i, (_, *emails) in enumerate(accounts):
    for e in emails:
        e = e.lower()
        if e in owner:
            a, b = find(owner[e]), find(i)
            parent[max(a, b)] = min(a, b)  # the root is always the earliest account
        else:
            owner[e] = i

groups = {}
for i in range(len(accounts)):
    groups.setdefault(find(i), []).append(i)

for root in sorted(groups):
    members = groups[root]
    name = accounts[root][0]
    emails = sorted({e.lower() for i in members for e in accounts[i][1:]})
    others = sorted({accounts[i][0] for i in members} - {name})
    line = " ".join([name] + emails)
    if others:
        line += " (also: " + " ".join(others) + ")"
    print(line)
