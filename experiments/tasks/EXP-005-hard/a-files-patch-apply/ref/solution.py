import re
import sys

CMD = re.compile(r"([dra]) ([0-9]+)(?: (.*))?")


def read_lines(path):
    with open(path) as f:
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


doc = read_lines("doc.txt")
n = len(doc)
changed = {}   # line number -> None (delete) or replacement text
after = {}     # line number -> list of inserted texts
for line in read_lines("edits.txt"):
    if line == "":
        continue
    m = CMD.fullmatch(line)
    if not m or (m.group(1) == "d") != (m.group(3) is None):
        sys.exit(1)
    op, num, text = m.group(1), int(m.group(2)), m.group(3)
    if op == "a":
        if num > n:
            sys.exit(1)
        after.setdefault(num, []).append(text)
    else:
        if not 1 <= num <= n or num in changed:
            sys.exit(1)
        changed[num] = text

out = after.get(0, [])[:]
for i, line in enumerate(doc, 1):
    if i not in changed:
        out.append(line)
    elif changed[i] is not None:
        out.append(changed[i])
    out.extend(after.get(i, []))

with open("out.txt", "w") as f:
    f.write("".join(x + "\n" for x in out))
deleted = sum(1 for v in changed.values() if v is None)
added = sum(len(v) for v in after.values())
print(f"deleted {deleted} replaced {len(changed) - deleted} added {added}")
print(f"lines {len(out)}")
