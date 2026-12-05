import json
import pathlib
import sys

limit = int(sys.argv[1])
flat = {}

def walk(value, path, depth):
    if isinstance(value, dict) and value:
        children = value.items()
    elif isinstance(value, list) and value:
        children = ((str(i), v) for i, v in enumerate(value))
    else:
        children = None
    if children is None or (limit and depth >= limit):
        flat[path] = value
        return
    for key, child in children:
        walk(child, f"{path}.{key}" if path else key, depth + 1)

walk(json.loads(pathlib.Path("input.json").read_text()), "", 0)
text = json.dumps(flat, separators=(",", ":"), sort_keys=True)
pathlib.Path("flat.json").write_text(text + "\n")
print(f"entries={len(flat)}")
