import json
import pathlib
import re
import sys

STEP = re.compile(r"(\*|[A-Za-z0-9_]+)?((?:\[(?:\*|-?[0-9]+)\])*)")

steps = []
for part in sys.argv[1].split("."):
    m = STEP.fullmatch(part)
    if part == "" or m is None:
        sys.exit(1)
    steps.append((m[1], re.findall(r"\[(\*|-?[0-9]+)\]", m[2])))

def by_name(v, name):
    if name == "*":
        if isinstance(v, dict):
            return [v[k] for k in sorted(v)]
        return list(v) if isinstance(v, list) else []
    return [v[name]] if isinstance(v, dict) and name in v else []

def by_selector(v, sel):
    if not isinstance(v, list):
        return []
    if sel == "*":
        return list(v)
    i = int(sel)
    if i < 0:
        i += len(v)
    return [v[i]] if 0 <= i < len(v) else []

current = [json.loads(pathlib.Path("data.json").read_text())]
for name, selectors in steps:
    if name is not None:
        current = [r for v in current for r in by_name(v, name)]
    for sel in selectors:
        current = [r for v in current for r in by_selector(v, sel)]

for v in current:
    print(json.dumps(v, separators=(",", ":"), sort_keys=True))
print(f"matches={len(current)}")
if current and all(isinstance(v, int) and not isinstance(v, bool) for v in current):
    print(f"sum={sum(current)}")
