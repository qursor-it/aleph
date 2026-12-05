with open("heap.txt") as f:
    lines = f.read().split("\n")
if lines and lines[-1] == "":
    lines.pop()

refs = {}     # live object -> set of objects it references
roots = set()


def names(s):
    return " ".join(sorted(s)) or "none"


for no, line in enumerate(lines, 1):
    f = line.split()
    cmd, args = (f[0], f[1:]) if f else ("", [])
    ok = True
    if cmd == "new" and len(args) == 1 and args[0] not in refs:
        refs[args[0]] = set()
    elif cmd == "ref" and len(args) == 2 and all(a in refs for a in args):
        refs[args[0]].add(args[1])
    elif cmd == "unref" and len(args) == 2 and args[0] in refs and args[1] in refs[args[0]]:
        refs[args[0]].discard(args[1])
    elif cmd == "root" and len(args) == 1 and args[0] in refs:
        roots.add(args[0])
    elif cmd == "unroot" and len(args) == 1 and args[0] in roots:
        roots.discard(args[0])
    elif cmd == "gc" and not args:
        marked = set(roots)
        stack = list(roots)
        while stack:
            for y in refs[stack.pop()]:
                if y not in marked:
                    marked.add(y)
                    stack.append(y)
        freed = set(refs) - marked
        for x in freed:
            del refs[x]
        print(f"gc freed {names(freed)}")
    else:
        ok = False
    if not ok:
        print(f"error line {no}")

print(f"live {names(refs)}")
print(f"roots {names(roots)}")
