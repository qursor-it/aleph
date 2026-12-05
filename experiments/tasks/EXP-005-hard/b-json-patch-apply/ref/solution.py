import json
import pathlib
import re

class Fail(Exception):
    pass

def tokens(path):
    if not isinstance(path, str):
        raise Fail()
    if path == "":
        return []
    if not path.startswith("/"):
        raise Fail()
    return path[1:].split("/")

def index(tok, arr, allow_end):
    if tok == "-" and allow_end:
        return len(arr)
    if not re.fullmatch(r"0|[1-9][0-9]*", tok):
        raise Fail()
    i = int(tok)
    if i > len(arr) or (i == len(arr) and not allow_end):
        raise Fail()
    return i

def get(doc, toks):
    cur = doc
    for t in toks:
        if isinstance(cur, dict) and t in cur:
            cur = cur[t]
        elif isinstance(cur, list):
            cur = cur[index(t, cur, False)]
        else:
            raise Fail()
    return cur

def add(doc, toks, value):
    if not toks:
        return value
    parent = get(doc, toks[:-1])
    if isinstance(parent, dict):
        parent[toks[-1]] = value
    elif isinstance(parent, list):
        parent.insert(index(toks[-1], parent, True), value)
    else:
        raise Fail()
    return doc

def remove(doc, toks):
    if not toks:
        raise Fail()
    parent = get(doc, toks[:-1])
    if isinstance(parent, dict) and toks[-1] in parent:
        return parent.pop(toks[-1])
    if isinstance(parent, list):
        return parent.pop(index(toks[-1], parent, False))
    raise Fail()

def same(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b

def apply(doc, op):
    if not isinstance(op, dict):
        raise Fail()
    kind, toks = op.get("op"), tokens(op.get("path"))
    if kind in ("add", "replace", "test") and "value" not in op:
        raise Fail()
    if kind == "add":
        return add(doc, toks, json.loads(json.dumps(op["value"])))
    if kind == "remove":
        remove(doc, toks)
        return doc
    if kind == "replace":
        get(doc, toks)
        if not toks:
            return op["value"]
        remove(doc, toks)
        return add(doc, toks, op["value"])
    if kind == "test":
        if not same(get(doc, toks), op["value"]):
            raise Fail()
        return doc
    if kind in ("move", "copy"):
        src = tokens(op.get("from"))
        value = json.loads(json.dumps(get(doc, src)))
        if kind == "move":
            if not src or toks[:len(src)] == src:
                raise Fail()
            remove(doc, src)
        return add(doc, toks, value)
    raise Fail()

doc = json.loads(pathlib.Path("doc.json").read_text())
ops = json.loads(pathlib.Path("patch.json").read_text())
for i, op in enumerate(ops):
    try:
        doc = apply(doc, op)
    except Fail:
        print(f"failed at {i}")
        break
else:
    pathlib.Path("result.json").write_text(json.dumps(doc, separators=(",", ":"), sort_keys=True) + "\n")
    print(f"applied={len(ops)}")
