import re
import sys

NAME = re.compile(r"[A-Za-z0-9_]+")


def fail():
    sys.exit(1)


variables = {}
with open("vars.txt") as f:
    for line in f.read().split("\n"):
        if line == "" or line.startswith("#"):
            continue
        if "=" not in line:
            fail()
        name, value = line.split("=", 1)
        if not NAME.fullmatch(name):
            fail()
        variables[name] = value

with open("template.txt") as f:
    tpl = f.read()

out = []
i = 0
while i < len(tpl):
    if tpl.startswith("\\{{", i):
        out.append("{{")
        i += 3
    elif tpl.startswith("{{", i):
        end = tpl.find("}}", i + 2)
        nl = tpl.find("\n", i + 2)
        if end < 0 or (0 <= nl < end):
            fail()
        content = tpl[i + 2:end]
        if "|" in content:
            name, default = content.split("|", 1)
        else:
            name, default = content, None
        if not NAME.fullmatch(name):
            fail()
        if name in variables:
            out.append(variables[name])
        elif default is not None:
            out.append(default)
        else:
            fail()
        i = end + 2
    else:
        out.append(tpl[i])
        i += 1
sys.stdout.write("".join(out))
