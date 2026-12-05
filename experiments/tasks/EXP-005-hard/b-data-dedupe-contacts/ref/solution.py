import pathlib

def norm(email):
    email = email.lower()
    if "@" in email:
        local, domain = email.split("@")
        return local.split("+")[0] + "@" + domain
    return email.split("+")[0]

groups = {}
order = []
lines = pathlib.Path("contacts.csv").read_text().splitlines()[1:]
for pos, line in enumerate(lines):
    rid, name, email, phone, updated = line.split(",")
    rec = {"pos": pos, "id": rid, "name": name, "email": norm(email), "phone": phone, "updated": updated}
    key = rec["email"] if rec["email"] else ("", pos)
    if key not in groups:
        groups[key] = []
        order.append(key)
    groups[key].append(rec)

def precedence(r):
    filled = (r["name"] != "") + (r["phone"] != "")
    return (-filled, tuple(-int(x) for x in r["updated"].split("-")), r["pos"])

out = ["id,name,email,phone,updated"]
for key in order:
    members = sorted(groups[key], key=precedence)
    win = members[0]
    name = next((m["name"] for m in members if m["name"]), "")
    phone = next((m["phone"] for m in members if m["phone"]), "")
    latest = max(m["updated"] for m in members)
    out.append(",".join([win["id"], name, win["email"], phone, latest]))
pathlib.Path("clean.csv").write_text("\n".join(out) + "\n")
print(f"kept={len(order)} removed={len(lines) - len(order)}")
