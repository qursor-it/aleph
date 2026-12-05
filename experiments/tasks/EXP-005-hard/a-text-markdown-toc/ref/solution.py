with open("doc.md") as f:
    lines = f.read().split("\n")

headings = []
in_fence = False
for line in lines:
    if line.startswith("```"):
        in_fence = not in_fence
        continue
    if in_fence:
        continue
    hashes = len(line) - len(line.lstrip("#"))
    if not 1 <= hashes <= 6 or line[hashes:hashes + 1] != " ":
        continue
    text = line[hashes:].strip(" ")
    if text:
        headings.append((hashes, text))


def slugify(text):
    out = []
    for c in text.lower():
        if c.isascii() and (c.isalnum() or c in "-_"):
            out.append(c)
        elif c == " ":
            out.append("-")
    return "".join(out) or "section"


used = set()
top = min((h[0] for h in headings), default=0)
for level, text in headings:
    base = slugify(text)
    slug = base
    k = 1
    while slug in used:
        slug = f"{base}-{k}"
        k += 1
    used.add(slug)
    print(f"{'  ' * (level - top)}- [{text}](#{slug})")
