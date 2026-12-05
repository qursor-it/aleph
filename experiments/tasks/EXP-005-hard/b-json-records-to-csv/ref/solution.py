import json
import pathlib

def text(v):
    if v is None:
        return ""
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, list):
        return ";".join(text(x) for x in v)
    return str(v)

def flatten(obj, prefix, cells):
    for key, val in obj.items():
        name = prefix + key
        if isinstance(val, dict):
            flatten(val, name + ".", cells)
        else:
            cells[name] = text(val)
    return cells

rows, skipped = [], 0
for rec in json.loads(pathlib.Path("records.json").read_text()):
    if isinstance(rec, dict):
        rows.append(flatten(rec, "", {}))
    else:
        skipped += 1
columns = sorted({c for r in rows for c in r})

def field(s):
    return f'"{s}"' if "," in s else s

out = ""
if rows:
    out = ",".join(columns) + "\n"
    out += "".join(",".join(field(r.get(c, "")) for c in columns) + "\n" for r in rows)
pathlib.Path("out.csv").write_text(out)
print(f"rows={len(rows)} columns={len(columns)} skipped={skipped}")
