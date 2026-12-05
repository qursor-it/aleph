import json
import pathlib
import sys

class Fail(Exception):
    pass

def merge(base, over):
    out = dict(base)
    for key in sorted(over):
        val = over[key]
        if key.startswith("+") and isinstance(val, list):
            name = key[1:]
            if name not in out:
                out[name] = list(val)
            elif isinstance(out[name], list):
                out[name] = out[name] + val
            else:
                raise Fail()
        elif val is None:
            out.pop(key, None)
        elif isinstance(val, dict):
            cur = out.get(key)
            out[key] = merge(cur if isinstance(cur, dict) else {}, val)
        else:
            out[key] = val
    return out

base = json.loads(pathlib.Path("base.json").read_text())
over = json.loads(pathlib.Path("override.json").read_text())
try:
    if not isinstance(base, dict) or not isinstance(over, dict):
        raise Fail()
    result = merge(base, over)
except Fail:
    sys.exit(1)
pathlib.Path("merged.json").write_text(json.dumps(result, separators=(",", ":"), sort_keys=True) + "\n")
