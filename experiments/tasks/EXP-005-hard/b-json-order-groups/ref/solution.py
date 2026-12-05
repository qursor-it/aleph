import json
import pathlib
import sys

field = sys.argv[1]

def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)

def valid_item(it):
    return (isinstance(it, dict) and isinstance(it.get("sku"), str) and is_int(it.get("qty"))
            and it["qty"] >= 1 and is_int(it.get("price")) and it["price"] >= 0)

groups = {}
skipped = 0
for order in json.loads(pathlib.Path("orders.json").read_text()):
    if not (isinstance(order, dict) and is_int(order.get("id")) and isinstance(order.get("items"), list)
            and all(valid_item(it) for it in order["items"])):
        skipped += 1
        continue
    key = order.get(field)
    key = key if isinstance(key, str) else "(none)"
    g = groups.setdefault(key, {"ids": [], "units": 0, "revenue": 0, "qty": {}})
    g["ids"].append(order["id"])
    for it in order["items"]:
        g["units"] += it["qty"]
        g["revenue"] += it["qty"] * it["price"]
        g["qty"][it["sku"]] = g["qty"].get(it["sku"], 0) + it["qty"]

out = []
for key in sorted(groups, key=lambda k: (-groups[k]["revenue"], k)):
    g = groups[key]
    top = min(g["qty"], key=lambda s: (-g["qty"][s], s)) if g["qty"] else None
    out.append({"key": key, "orders": len(g["ids"]), "units": g["units"], "revenue": g["revenue"],
                "top_sku": top, "ids": sorted(g["ids"])})
text = json.dumps({"groups": out, "skipped": skipped}, separators=(",", ":"))
pathlib.Path("summary.json").write_text(text + "\n")
print(len(out))
