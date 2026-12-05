import sys

width = int(sys.argv[1])
with open("text.txt") as f:
    raw = f.read().split("\n")

paragraphs = []
current = []
for line in raw:
    words = line.split()
    if words:
        current.extend(words)
    elif current:
        paragraphs.append(current)
        current = []
if current:
    paragraphs.append(current)


def fill(words):
    lines = []
    line = []
    length = 0
    for w in words:
        if line and length + 1 + len(w) > width:
            lines.append(line)
            line, length = [], 0
        length = len(w) if not line else length + 1 + len(w)
        line.append(w)
    lines.append(line)
    return lines


def justify(line):
    if len(line) == 1:
        return line[0]
    gaps = len(line) - 1
    spaces = width - sum(len(w) for w in line)
    base, extra = divmod(spaces, gaps)
    out = line[0]
    for i, w in enumerate(line[1:]):
        out += " " * (base + (1 if i < extra else 0)) + w
    return out


blocks = []
for words in paragraphs:
    lines = fill(words)
    rendered = [justify(l) for l in lines[:-1]] + [" ".join(lines[-1])]
    blocks.append("".join(l + "\n" for l in rendered))
sys.stdout.write("\n".join(blocks))
