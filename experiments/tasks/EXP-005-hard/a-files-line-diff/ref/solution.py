def read_lines(path):
    with open(path) as f:
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


a = read_lines("old.txt")
b = read_lines("new.txt")
n, m = len(a), len(b)
L = [[0] * (m + 1) for _ in range(n + 1)]
for i in range(n - 1, -1, -1):
    for j in range(m - 1, -1, -1):
        L[i][j] = L[i + 1][j + 1] + 1 if a[i] == b[j] else max(L[i + 1][j], L[i][j + 1])

out = []
i = j = 0
while i < n and j < m:
    if a[i] == b[j]:
        out.append(" " + a[i])
        i += 1
        j += 1
    elif L[i + 1][j] >= L[i][j + 1]:
        out.append("-" + a[i])
        i += 1
    else:
        out.append("+" + b[j])
        j += 1
out += ["-" + x for x in a[i:]] + ["+" + x for x in b[j:]]

with open("diff.txt", "w") as f:
    f.write("".join(line + "\n" for line in out))
added = sum(1 for x in out if x[0] == "+")
removed = sum(1 for x in out if x[0] == "-")
print(f"added {added} removed {removed} unchanged {len(out) - added - removed}")
