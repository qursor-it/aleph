import sys

with open("code.txt") as f:
    text = f.read()

OPEN = {"(": ")", "[": "]", "{": "}"}
CLOSE = {")": "(", "]": "[", "}": "{"}
stack = []
pairs = 0
line, col = 1, 1
i = 0
n = len(text)


def done(msg):
    print(msg)
    sys.exit(0)


while i < n:
    c = text[i]
    if c == '"':
        sl, sc = line, col
        i += 1
        col += 1
        while True:
            if i >= n or text[i] == "\n":
                done(f"unterminated string at {sl}:{sc}")
            if text[i] == '"':
                break
            if text[i] == "\\":
                if i + 1 >= n or text[i + 1] == "\n":
                    done(f"unterminated string at {sl}:{sc}")
                i += 1
                col += 1
            i += 1
            col += 1
    elif c == "#":
        while i < n and text[i] != "\n":
            i += 1
        continue
    elif c in OPEN:
        stack.append((c, line, col))
    elif c in CLOSE:
        if not stack:
            done(f"unexpected {c} at {line}:{col}")
        top, tl, tc = stack[-1]
        if OPEN[top] != c:
            done(f"mismatched {c} at {line}:{col}, opened {top} at {tl}:{tc}")
        stack.pop()
        pairs += 1
    if c == "\n":
        line += 1
        col = 1
    else:
        col += 1
    i += 1

if stack:
    top, tl, tc = stack[-1]
    done(f"unclosed {top} at {tl}:{tc}")
print(f"ok {pairs}")
