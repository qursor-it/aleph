import json
import pathlib

def dump(v):
    return json.dumps(v, separators=(",", ":"), sort_keys=True)

def same(a, b):
    return type(a) is type(b) and a == b

lines = []

def diff(old, new, path):
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(set(old) | set(new)):
            p = f"{path}.{key}"
            if key not in new:
                lines.append(f"- {p} {dump(old[key])}")
            elif key not in old:
                lines.append(f"+ {p} {dump(new[key])}")
            else:
                diff(old[key], new[key], p)
    elif isinstance(old, list) and isinstance(new, list):
        for i in range(max(len(old), len(new))):
            p = f"{path}[{i}]"
            if i >= len(new):
                lines.append(f"- {p} {dump(old[i])}")
            elif i >= len(old):
                lines.append(f"+ {p} {dump(new[i])}")
            else:
                diff(old[i], new[i], p)
    elif not same(old, new):
        lines.append(f"~ {path} {dump(old)} -> {dump(new)}")

diff(json.loads(pathlib.Path("old.json").read_text()), json.loads(pathlib.Path("new.json").read_text()), "$")
for line in lines:
    print(line)
print(f"changes={len(lines)}")
