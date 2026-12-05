def normalize_email(raw):
    email = raw.lower()
    if email.count("@") != 1 or " " in email:
        return None
    local, domain = email.split("@")
    local = local.split("+", 1)[0]
    if not local or not domain:
        return None
    return local + "@" + domain


with open("contacts.csv") as f:
    lines = f.read().split("\n")

groups = {}
invalid = []
rows = 0
for no, line in enumerate(lines[1:], 2):
    if line == "":
        continue
    rows += 1
    fields = [x.strip(" ") for x in line.split(",")]
    if len(fields) != 3:
        invalid.append(f"{no} fields")
        continue
    name, email, phone = fields
    email = normalize_email(email)
    if email is None:
        invalid.append(f"{no} email")
        continue
    phone = "".join(c for c in phone if c.isdigit())
    if email not in groups:
        groups[email] = [name, phone]
    else:
        rec = groups[email]
        rec[0] = rec[0] or name
        rec[1] = rec[1] or phone

with open("unique.csv", "w") as f:
    f.write("name,email,phone\n")
    for email, (name, phone) in groups.items():
        f.write(f"{name},{email},{phone}\n")
with open("invalid.txt", "w") as f:
    f.write("".join(x + "\n" for x in invalid))
valid = rows - len(invalid)
print(f"rows {rows} unique {len(groups)} duplicates {valid - len(groups)} invalid {len(invalid)}")
