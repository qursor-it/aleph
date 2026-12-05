def read_lines(path):
    with open(path) as f:
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def glob(p, s):
    # ok[j] is True when p[:i] matches s[:j]
    ok = [True] + [False] * len(s)
    for c in p:
        if c == "*":
            for j in range(1, len(s) + 1):
                ok[j] = ok[j] or ok[j - 1]
        else:
            ok = [False] + [ok[j] and (c == "?" or c == s[j]) for j in range(len(s))]
    return ok[len(s)]


TARGETS = ("error", "warn", "info", "drop")
rules = []
bad = 0
for line in read_lines("rules.txt"):
    if line == "" or line.startswith("#"):
        continue
    pattern, sep, target = line.partition(" -> ")
    if not sep or not pattern or target not in TARGETS:
        bad += 1
        continue
    rules.append((pattern, target))

routed = {t: [] for t in TARGETS}
for line in read_lines("app.log"):
    if line == "":
        continue
    target = next((t for p, t in rules if glob(p, line)), "info")
    routed[target].append(line)

for t in ("error", "warn", "info"):
    with open(f"{t}.log", "w") as f:
        f.write("".join(line + "\n" for line in routed[t]))
for t in TARGETS:
    print(f"{t} {len(routed[t])}")
print(f"badrules {bad}")
