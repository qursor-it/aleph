import re

NAME = re.compile(r"[A-Za-z0-9_.-]+")
sections = {}
current = "global"
errors = []

with open("config.ini") as f:
    lines = f.read().split("\n")
if lines and lines[-1] == "":
    lines.pop()

for no, raw in enumerate(lines, 1):
    line = raw.strip(" \t")
    if line == "" or line[0] in ";#":
        continue
    if line.startswith("["):
        name = line[1:-1].strip(" \t") if line.endswith("]") and len(line) >= 2 else ""
        if NAME.fullmatch(name):
            current = name.lower()
            sections.setdefault(current, {})
        else:
            errors.append(f"line {no}: bad section")
    elif "=" in line:
        key, value = line.split("=", 1)
        key = key.strip(" \t")
        if NAME.fullmatch(key):
            sections.setdefault(current, {})[key.lower()] = value.strip(" \t")
        else:
            errors.append(f"line {no}: bad key")
    else:
        errors.append(f"line {no}: bad line")

blocks = []
keys = 0
for name in sorted(sections):
    items = sections[name]
    if not items:
        continue
    keys += len(items)
    blocks.append(f"[{name}]\n" + "".join(f"{k}={items[k]}\n" for k in sorted(items)))
with open("out.ini", "w") as f:
    f.write("\n".join(blocks))
for e in errors:
    print(e)
print(f"sections {len(blocks)} keys {keys}")
