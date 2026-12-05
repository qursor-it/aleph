import json
import pathlib
import sys

limit = int(sys.argv[1])

def valid(node):
    if not isinstance(node, dict):
        return False
    name, budget = node.get("name"), node.get("budget")
    if not isinstance(name, str) or not name:
        return False
    if not isinstance(budget, int) or isinstance(budget, bool) or budget < 0:
        return False
    kids = node.get("children", [])
    return isinstance(kids, list) and all(valid(k) for k in kids)

def total(node):
    node["_total"] = node["budget"] + sum(total(k) for k in node.get("children", []))
    return node["_total"]

def stats(node, depth):
    kids = node.get("children", [])
    n, d = 1, depth
    for k in kids:
        kn, kd = stats(k, depth + 1)
        n, d = n + kn, max(d, kd)
    return n, d

lines = []

def render(node, indent):
    lines.append(f"{indent}{node['name']} own={node['budget']} total={node['_total']}")
    kids = sorted(node.get("children", []), key=lambda k: (-k["_total"], k["name"]))
    small = [k for k in kids if k["_total"] < limit]
    for k in kids:
        if k["_total"] >= limit:
            render(k, indent + "  ")
    if small:
        lines.append(f"{indent}  ... {len(small)} more, total={sum(k['_total'] for k in small)}")

root = json.loads(pathlib.Path("org.json").read_text())
if not valid(root):
    sys.exit(1)
total(root)
render(root, "")
pathlib.Path("report.txt").write_text("".join(l + "\n" for l in lines))
n, d = stats(root, 0)
print(f"nodes={n} max_depth={d}")
