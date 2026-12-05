class Fail(Exception):
    def __init__(self, col, msg):
        self.col, self.msg = col, msg


def tokenize(line):
    toks = []
    i = 0
    while i < len(line):
        c = line[i]
        if c == " ":
            i += 1
        elif c.isdigit():
            j = i
            while j < len(line) and line[j].isdigit():
                j += 1
            toks.append(("num", int(line[i:j]), i + 1))
            i = j
        elif c in "+-*/%()":
            toks.append((c, None, i + 1))
            i += 1
        else:
            raise Fail(i + 1, "unexpected character")
    return toks


def parse(toks, end_col):
    pos = 0

    def peek():
        return toks[pos] if pos < len(toks) else ("end", None, end_col)

    def binary(sub, ops):
        nonlocal pos
        node = sub()
        while peek()[0] in ops:
            op = toks[pos]
            pos += 1
            node = ("bin", op[0], op[2], node, sub())
        return node

    def expr():
        return binary(term, "+-")

    def term():
        return binary(unary, "*/%")

    def unary():
        nonlocal pos
        t = peek()
        if t[0] == "-":
            pos += 1
            return ("neg", unary())
        if t[0] == "num":
            pos += 1
            return ("num", t[1])
        if t[0] == "(":
            pos += 1
            node = expr()
            if peek()[0] != ")":
                bad(peek())
            pos += 1
            return node
        bad(t)

    def bad(t):
        raise Fail(t[2], "unexpected end" if t[0] == "end" else "unexpected token")

    node = expr()
    if pos < len(toks):
        bad(toks[pos])
    return node


def evaluate(node):
    if node[0] == "num":
        return node[1]
    if node[0] == "neg":
        return -evaluate(node[1])
    _, op, col, left, right = node
    a, b = evaluate(left), evaluate(right)
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    if op == "*":
        return a * b
    if b == 0:
        raise Fail(col, "division by zero")
    q = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        q = -q
    return q if op == "/" else a - q * b


with open("exprs.txt") as f:
    lines = f.read().split("\n")
for line in lines:
    if line.strip(" ") == "":
        continue
    try:
        print(evaluate(parse(tokenize(line), len(line) + 1)))
    except Fail as e:
        print(f"error at {e.col}: {e.msg}")
