import json
import pathlib
import re
import sys

lines = pathlib.Path("table.csv").read_text().split("\n")[:-1]
if not lines:
    sys.exit(1)
cols = []
for col in lines[0].split(","):
    m = re.fullmatch(r"([A-Za-z0-9_]+):(str|int|bool|list)", col)
    if not m or any(m[1] == c[0] for c in cols):
        sys.exit(1)
    cols.append((m[1], m[2]))

TRUE, FALSE = {"true", "yes", "1"}, {"false", "no", "0"}
errors, records = [], []
for n, line in enumerate(lines[1:], 2):
    fields = line.split(",")
    if len(fields) != len(cols):
        errors.append({"column": "*", "line": n})
        continue
    rec, bad = {}, False
    for (name, typ), f in zip(cols, fields):
        if typ == "str":
            rec[name] = f
        elif typ == "list":
            rec[name] = f.split("|") if f else []
        elif f == "":
            rec[name] = None
        elif typ == "int" and re.fullmatch(r"-?[0-9]+", f):
            rec[name] = int(f)
        elif typ == "bool" and f.lower() in TRUE | FALSE:
            rec[name] = f.lower() in TRUE
        else:
            errors.append({"column": name, "line": n})
            bad = True
    if not bad:
        records.append(rec)
text = json.dumps({"errors": errors, "records": records}, separators=(",", ":"), sort_keys=True)
pathlib.Path("out.json").write_text(text + "\n")
print(f"records={len(records)} errors={len(errors)}")
