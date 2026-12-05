import sys

mode = sys.argv[1]
with open("in.txt") as f:
    lines = f.read().split("\n")
if lines and lines[-1] == "":
    lines.pop()


def encode(line):
    out = []
    i = 0
    while i < len(line):
        c = line[i]
        j = i
        while j < len(line) and line[j] == c:
            j += 1
        n = j - i
        if c.isdigit() or c == "\\":
            out.append(f"{n}\\{c}")
        elif n >= 3:
            out.append(f"{n}{c}")
        else:
            out.append(c * n)
        i = j
    return "".join(out)


def decode(line):
    out = []
    i = 0
    while i < len(line):
        c = line[i]
        if c.isdigit():
            j = i
            while j < len(line) and line[j].isdigit():
                j += 1
            count = line[i:j]
            if count[0] == "0" or j >= len(line):
                return None
            if line[j] == "\\":
                if j + 1 >= len(line):
                    return None
                ch, i = line[j + 1], j + 2
            else:
                ch, i = line[j], j + 1
            out.append(ch * int(count))
        elif c == "\\":
            return None
        else:
            out.append(c)
            i += 1
    return "".join(out)


result = []
for line in lines:
    r = encode(line) if mode == "encode" else decode(line)
    if r is None:
        sys.exit(1)
    result.append(r)
with open("out.txt", "w") as f:
    f.write("".join(r + "\n" for r in result))
print(f"{len(result)} {sum(map(len, lines))} {sum(map(len, result))}")
