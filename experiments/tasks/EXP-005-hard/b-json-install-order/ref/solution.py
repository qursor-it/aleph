import json
import pathlib
import sys

pkgs = json.loads(pathlib.Path("packages.json").read_text())

def write(obj):
    pathlib.Path("plan.json").write_text(json.dumps(obj, separators=(",", ":")) + "\n")

needed, missing, todo = set(), set(), list(sys.argv[1:])
while todo:
    name = todo.pop()
    if name in needed or name in missing:
        continue
    if name not in pkgs:
        missing.add(name)
        continue
    needed.add(name)
    todo.extend(pkgs[name]["deps"])

if missing:
    write({"error": "missing", "names": sorted(missing)})
    sys.exit(0)

order, done = [], set()
remaining = set(needed)
while remaining:
    ready = [p for p in remaining if all(d in done for d in pkgs[p]["deps"])]
    if not ready:
        write({"error": "cycle", "names": sorted(remaining)})
        sys.exit(0)
    nxt = min(ready)
    order.append(nxt)
    done.add(nxt)
    remaining.remove(nxt)
write({"order": order, "total_size": sum(pkgs[p]["size"] for p in needed)})
