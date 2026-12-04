#!/usr/bin/env python3
"""Convert between the E2 surface syntax and canonical prefix Aleph.

Usage:
  python3 surface.py to-prefix FILE
  python3 surface.py to-surface FILE.aph

The conversion is line by line, so output line N always corresponds to input
line N. Standard library only.
"""
import json
import os
import pathlib
import re
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
DEFAULT_ALEPH = REPO_ROOT / "target" / "debug" / "aleph"

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
FNREF = re.compile(r"@[A-Za-z_][A-Za-z0-9_]*")
FIELD = re.compile(r"\.[A-Za-z_][A-Za-z0-9_]*")

BINARY = {
    "or": 1,
    "and": 2,
    "==": 4,
    "!=": 4,
    "<": 4,
    "<=": 4,
    ">": 4,
    ">=": 4,
    "+": 5,
    "-": 5,
    "*": 6,
    "/": 6,
    "%": 6,
}
NOT_PREC = 3
UNARY_PREC = 7


class SurfaceError(Exception):
    def __init__(self, line, col, why):
        super().__init__(why)
        self.line = line
        self.col = col
        self.why = why


class Token:
    __slots__ = ("kind", "text", "col")

    def __init__(self, kind, text, col):
        self.kind = kind
        self.text = text
        self.col = col


class Expr:
    __slots__ = ("kind", "text", "children", "arms")

    def __init__(self, kind, text="", children=None, arms=None):
        self.kind = kind
        self.text = text
        self.children = children or []
        self.arms = arms or []


def tokenize(text, line, base_col=0):
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in " \t":
            i += 1
            continue
        col = base_col + i + 1

        if ch == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                j += 1
            else:
                raise SurfaceError(line, col, "unterminated string")
            tokens.append(Token("str", text[i:j], col))
            i = j
            continue

        if ch.isdigit():
            j = i
            while j < n and text[j].isdigit():
                j += 1
            kind = "int"
            if j < n and text[j] == "." and j + 1 < n and text[j + 1].isdigit():
                j += 1
                while j < n and text[j].isdigit():
                    j += 1
                kind = "float"
            tokens.append(Token(kind, text[i:j], col))
            i = j
            continue

        if ch == "@":
            match = FNREF.match(text, i)
            if match is None:
                raise SurfaceError(line, col, "expected a function name after @")
            tokens.append(Token("fnref", match.group(0), col))
            i = match.end()
            continue

        if ch == ".":
            match = FIELD.match(text, i)
            if match is None:
                raise SurfaceError(line, col, "expected a field name after .")
            tokens.append(Token("field", match.group(0), col))
            i = match.end()
            continue

        if ch.isalpha() or ch == "_":
            match = IDENT.match(text, i)
            tokens.append(Token("ident", match.group(0), col))
            i = match.end()
            continue

        if text.startswith("=>", i):
            tokens.append(Token("arrow", "=>", col))
            i += 2
            continue
        for op in ("==", "!=", "<=", ">="):
            if text.startswith(op, i):
                tokens.append(Token("op", op, col))
                i += 2
                break
        else:
            if ch in "+-*/%<>":
                tokens.append(Token("op", ch, col))
                i += 1
                continue
            if ch == "=":
                tokens.append(Token("eq", ch, col))
                i += 1
                continue
            if ch == "(":
                tokens.append(Token("lparen", ch, col))
                i += 1
                continue
            if ch == ")":
                tokens.append(Token("rparen", ch, col))
                i += 1
                continue
            if ch == "[":
                tokens.append(Token("lbracket", ch, col))
                i += 1
                continue
            if ch == "]":
                tokens.append(Token("rbracket", ch, col))
                i += 1
                continue
            if ch == ",":
                tokens.append(Token("comma", ch, col))
                i += 1
                continue
            raise SurfaceError(line, col, "unexpected character %r" % ch)
    return tokens


class Parser:
    def __init__(self, tokens, line):
        self.tokens = tokens
        self.line = line
        self.pos = 0

    def peek(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def advance(self):
        token = self.peek()
        if token is None:
            if self.tokens:
                last = self.tokens[-1]
                col = last.col + len(last.text)
            else:
                col = 1
            raise SurfaceError(self.line, col, "unexpected end of line")
        self.pos += 1
        return token

    def at(self, kind, text=None):
        token = self.peek()
        return token is not None and token.kind == kind and (text is None or token.text == text)

    def expect(self, kind, text=None, why=None):
        if not self.at(kind, text):
            token = self.peek()
            if token is not None:
                col = token.col
            elif self.tokens:
                last = self.tokens[-1]
                col = last.col + len(last.text)
            else:
                col = 1
            found = token.text if token is not None else "end of line"
            message = why or "expected %s, found %s" % (text or kind, found)
            raise SurfaceError(self.line, col, message)
        return self.advance()

    def finish(self):
        token = self.peek()
        if token is not None:
            raise SurfaceError(self.line, token.col, "unexpected token %r" % token.text)

    def parse_expr(self, min_prec=0):
        left = self.parse_prefix()
        while True:
            token = self.peek()
            if token is None or token.kind not in ("op", "ident"):
                break
            op = token.text
            if op not in BINARY:
                break
            prec = BINARY[op]
            if prec < min_prec:
                break
            self.advance()
            right = self.parse_expr(prec + 1)
            left = Expr("binary", op, [left, right])
        return left

    def parse_prefix(self):
        token = self.advance()

        if token.kind == "op" and token.text == "-":
            operand = self.parse_expr(UNARY_PREC)
            if operand.kind == "literal" and operand.text[:1].isdigit():
                return Expr("literal", "-" + operand.text)
            return Expr("unary", "neg", [operand])

        if token.kind == "ident" and token.text == "not":
            return Expr("unary", "not", [self.parse_expr(NOT_PREC)])

        if token.kind in ("int", "float", "str"):
            return Expr("literal", token.text)
        if token.kind == "fnref":
            return Expr("fnref", token.text)
        if token.kind == "field":
            if not self.at("lparen"):
                raise SurfaceError(
                    self.line, token.col, "expected ( after %s" % token.text
                )
            return Expr("field", token.text, self.parse_args())

        if token.kind == "ident":
            if self.at("lparen") and token.text == "if":
                return self.parse_if()
            if self.at("lparen") and token.text == "lam":
                return self.parse_lam()
            if self.at("lparen") and token.text == "match":
                return self.parse_match()
            if self.at("lparen"):
                return Expr("call", token.text, self.parse_args())
            return Expr("var", token.text)

        if token.kind == "lparen":
            value = self.parse_expr()
            self.expect("rparen")
            return value

        if token.kind == "lbracket":
            values = []
            if not self.at("rbracket"):
                while True:
                    values.append(self.parse_expr())
                    if self.at("comma"):
                        self.advance()
                        continue
                    break
            self.expect("rbracket")
            return Expr("list", "", values)

        raise SurfaceError(self.line, token.col, "unexpected token %r" % token.text)

    def parse_args(self):
        self.expect("lparen")
        args = []
        if not self.at("rparen"):
            while True:
                args.append(self.parse_expr())
                if self.at("comma"):
                    self.advance()
                    continue
                break
        self.expect("rparen")
        return args

    def parse_if(self):
        self.expect("lparen")
        cond = self.parse_expr()
        self.expect("comma")
        then = self.parse_expr()
        self.expect("comma")
        other = self.parse_expr()
        self.expect("rparen")
        return Expr("if", "", [cond, then, other])

    def parse_lam(self):
        self.expect("lparen")
        binders = []
        if not self.at("rparen"):
            while True:
                binders.append(self.expect("ident").text)
                if self.at("comma"):
                    self.advance()
                    continue
                break
        self.expect("rparen")
        self.expect("arrow", why="expected => after lambda binders")
        body = self.parse_expr()
        return Expr("lam", binders, [body])

    def parse_match(self):
        self.expect("lparen")
        value = self.parse_expr()
        self.expect("comma")
        arms = []
        while not self.at("rparen"):
            variant = self.expect("ident").text
            binders = []
            while self.at("ident"):
                binders.append(self.advance().text)
            self.expect("arrow", why="expected => in match arm")
            body = self.parse_expr()
            arms.append((variant, binders, body))
            if self.at("comma"):
                self.advance()
                continue
            break
        self.expect("rparen")
        return Expr("match", "", [value], arms)


def render(expr):
    kind = expr.kind
    if kind in ("literal", "var", "fnref"):
        return expr.text
    if kind == "call":
        parts = [expr.text] + [render(child) for child in expr.children]
        return " ".join(parts)
    if kind == "field":
        parts = [expr.text] + [render(child) for child in expr.children]
        return " ".join(parts)
    if kind == "unary":
        return "%s %s" % (expr.text, render(expr.children[0]))
    if kind == "binary":
        return "%s %s %s" % (
            expr.text,
            render(expr.children[0]),
            render(expr.children[1]),
        )
    if kind == "if":
        return "if %s %s %s" % tuple(render(child) for child in expr.children)
    if kind == "lam":
        parts = ["lam"] + expr.text + [render(expr.children[0])]
        return " ".join(parts)
    if kind == "list":
        return "[%s]" % " ".join(render(child) for child in expr.children)
    if kind == "match":
        parts = ["match", render(expr.children[0])]
        for variant, binders, body in expr.arms:
            parts.append(variant)
            parts.extend(binders)
            parts.append(render(body))
        return " ".join(parts)
    raise AssertionError("unknown expression kind %r" % kind)


def parse_tokens(tokens, line):
    parser = Parser(tokens, line)
    expr = parser.parse_expr()
    parser.finish()
    return expr


def split_eq(tokens):
    depth = 0
    for index, token in enumerate(tokens):
        if token.kind in ("lparen", "lbracket"):
            depth += 1
        elif token.kind in ("rparen", "rbracket"):
            depth -= 1
        elif token.kind == "eq" and depth == 0:
            return index
    return None


ITEM = re.compile(r"(use|type|fn|doc)\b")


def convert_line(raw, lineno):
    content = raw.lstrip(" \t")
    indent = raw[: len(raw) - len(content)]
    if not content:
        return ""
    if ITEM.match(content):
        return raw

    base_col = len(indent)
    tokens = tokenize(content, lineno, base_col)
    first = tokens[0]
    word = first.text if first.kind == "ident" else None

    if word == "ex":
        eq = split_eq(tokens[1:])
        if eq is None:
            raise SurfaceError(lineno, first.col, "expected = in ex")
        left = parse_tokens(tokens[1 : eq + 1], lineno)
        right = parse_tokens(tokens[eq + 2 :], lineno)
        return "%sex %s = %s" % (indent, render(left), render(right))

    if word == "let":
        if len(tokens) < 4 or tokens[1].kind != "ident" or tokens[2].kind != "eq":
            raise SurfaceError(lineno, first.col, "expected let NAME = EXPR")
        value = parse_tokens(tokens[3:], lineno)
        return "%slet %s %s" % (indent, tokens[1].text, render(value))

    if word == "do":
        value = parse_tokens(tokens[1:], lineno)
        return "%sdo %s" % (indent, render(value))

    if word == "guard" and len(tokens) > 1 and tokens[1].kind == "lparen":
        parser = Parser(tokens[1:], lineno)
        parser.expect("lparen")
        cond = parser.parse_expr()
        parser.expect("comma")
        value = parser.parse_expr()
        parser.expect("rparen")
        parser.finish()
        return "%sif %s %s" % (indent, render(cond), render(value))

    expr = parse_tokens(tokens, lineno)
    return indent + render(expr)


def convert(text):
    lines = text.split("\n")
    return "\n".join(convert_line(line, index + 1) for index, line in enumerate(lines))


def escape_str(value):
    text = []
    for ch in value:
        if ch == "\n":
            text.append("\\n")
        elif ch == "\t":
            text.append("\\t")
        elif ch == '"':
            text.append('\\"')
        elif ch == "\\":
            text.append("\\\\")
        else:
            text.append(ch)
    return "".join(text)


def type_text(ty):
    kind = ty["kind"]
    if kind in ("i64", "f64", "bool", "str", "unit", "json"):
        return kind
    if kind == "named":
        return ty["name"]
    if kind == "list":
        return "list " + type_text(ty["elem"])
    if kind == "opt":
        return "opt " + type_text(ty["elem"])
    if kind == "res":
        return "res %s %s" % (type_text(ty["ok"]), type_text(ty["err"]))
    if kind == "dict":
        return "dict %s %s" % (type_text(ty["key"]), type_text(ty["val"]))
    raise ValueError("unknown type kind %r" % kind)


def type_expr(ty):
    kind = ty["kind"]
    if kind in ("i64", "f64", "bool", "str", "unit", "json"):
        return kind
    if kind == "named":
        return ty["name"]
    if kind == "list":
        return "list(%s)" % type_expr(ty["elem"])
    if kind == "opt":
        return "opt(%s)" % type_expr(ty["elem"])
    if kind == "res":
        return "res(%s, %s)" % (type_expr(ty["ok"]), type_expr(ty["err"]))
    if kind == "dict":
        return "dict(%s, %s)" % (type_expr(ty["key"]), type_expr(ty["val"]))
    raise ValueError("unknown type kind %r" % kind)


def expr_precedence(expr):
    kind = expr["kind"]
    if kind == "bin_op":
        return BINARY[expr["op"]]
    if kind == "un_op":
        return NOT_PREC if expr["op"] == "not" else UNARY_PREC
    return 100


def child_text(expr, parent_prec, right=False):
    text = surface_expr(expr)
    prec = expr_precedence(expr)
    if prec < parent_prec or (right and prec == parent_prec):
        return "(" + text + ")"
    return text


def surface_expr(expr):
    kind = expr["kind"]

    if kind == "int":
        return str(expr["value"])
    if kind == "float":
        return expr["value"]
    if kind == "str":
        return '"' + escape_str(expr["value"]) + '"'
    if kind == "bool":
        return "true" if expr["value"] else "false"
    if kind == "nil":
        return "nil"
    if kind == "var":
        return expr["name"]
    if kind == "fn_ref":
        return "@" + expr["name"]

    if kind == "call":
        args = ", ".join(surface_expr(arg) for arg in expr["args"])
        return "%s(%s)" % (expr["callee"], args)

    if kind == "bin_op":
        prec = BINARY[expr["op"]]
        left = child_text(expr["lhs"], prec)
        right = child_text(expr["rhs"], prec, right=True)
        return "%s %s %s" % (left, expr["op"], right)

    if kind == "un_op":
        if expr["op"] == "not":
            return "not " + child_text(expr["operand"], NOT_PREC)
        operand = expr["operand"]
        if operand["kind"] in ("int", "float"):
            return "neg(%s)" % surface_expr(operand)
        return "-" + child_text(operand, UNARY_PREC)

    if kind == "if":
        return "if(%s, %s, %s)" % (
            surface_expr(expr["cond"]),
            surface_expr(expr["then"]),
            surface_expr(expr["else"]),
        )

    if kind == "list":
        return "[%s]" % ", ".join(surface_expr(elem) for elem in expr["elems"])
    if kind == "empty_list":
        return "[]"
    if kind == "empty":
        return "empty(%s)" % type_expr(expr["ty"])
    if kind == "dict":
        return type_expr(expr["ty"])

    if kind == "field":
        return ".%s(%s)" % (expr["name"], surface_expr(expr["value"]))
    if kind == "some":
        return "some(%s)" % surface_expr(expr["value"])
    if kind == "none":
        return "none(%s)" % type_expr(expr["ty"])
    if kind == "ok":
        return "ok(%s)" % surface_expr(expr["value"])
    if kind == "err":
        return "err(%s)" % surface_expr(expr["value"])
    if kind == "try":
        return "try(%s)" % surface_expr(expr["value"])
    if kind == "else":
        return "else(%s, %s)" % (
            surface_expr(expr["value"]),
            surface_expr(expr["default"]),
        )
    if kind == "has":
        return "has(%s)" % surface_expr(expr["value"])
    if kind == "is_ok":
        return "isok(%s)" % surface_expr(expr["value"])

    if kind == "match":
        parts = [surface_expr(expr["value"])]
        for arm in expr["arms"]:
            pattern = [arm["variant"]] + arm["binders"]
            parts.append(" ".join(pattern) + " => " + surface_expr(arm["body"]))
        return "match(%s)" % ", ".join(parts)

    if kind == "lam":
        binders = ", ".join(expr["binders"])
        return "lam(%s) => %s" % (binders, surface_expr(expr["body"]))

    raise ValueError("unknown expression kind %r" % kind)


def use_text(item):
    text = "use " + item["cap"]
    if item.get("path") is not None:
        text += ' "' + escape_str(item["path"]) + '"'
    return text


def typedef_text(item):
    text = "type " + item["name"]
    for field in item["fields"]:
        text += " %s:%s" % (field["name"], type_text(field["ty"]))
    for variant in item["variants"]:
        text += " | " + variant["name"]
        for field in variant["fields"]:
            text += " %s:%s" % (field["name"], type_text(field["ty"]))
    return text


def fn_header(fn):
    parts = ["fn", fn["name"]]
    for param in fn["params"]:
        parts.append("%s:%s" % (param["name"], type_text(param["ty"])))
    parts.append("->")
    parts.append(type_text(fn["ret"]))
    return " ".join(parts)


def doc_line(fn, lines):
    candidates = [example["line"] for example in fn["examples"]]
    candidates.extend(stmt["line"] for stmt in fn["stmts"])
    candidates.append(fn["result"]["line"])
    end = min(candidates)
    for lineno in range(fn["line"] + 1, end):
        if lineno <= len(lines) and lines[lineno - 1].lstrip().startswith("doc "):
            return lineno
    return fn["line"] + 1


def to_surface(source, tree):
    lines = source.split("\n")

    def put(lineno, text):
        while len(lines) < lineno:
            lines.append("")
        lines[lineno - 1] = text

    for item in tree.get("uses", []):
        put(item["line"], use_text(item))
    for item in tree.get("types", []):
        put(item["line"], typedef_text(item))
    for fn in tree.get("fns", []):
        put(fn["line"], fn_header(fn))
        if fn.get("doc") is not None:
            put(doc_line(fn, lines), ' doc "' + escape_str(fn["doc"]) + '"')
        for example in fn["examples"]:
            put(
                example["line"],
                " ex %s = %s"
                % (surface_expr(example["lhs"]), surface_expr(example["rhs"])),
            )
        for stmt in fn["stmts"]:
            kind = stmt["kind"]
            if kind == "let":
                text = " let %s = %s" % (
                    stmt["name"],
                    surface_expr(stmt["value"]),
                )
            elif kind == "do":
                text = " do " + surface_expr(stmt["value"])
            elif kind == "guard":
                text = " guard(%s, %s)" % (
                    surface_expr(stmt["cond"]),
                    surface_expr(stmt["value"]),
                )
            else:
                raise ValueError("unknown statement kind %r" % kind)
            put(stmt["line"], text)
        put(fn["result"]["line"], " " + surface_expr(fn["result"]))

    return "\n".join(lines)


def aleph_binary(aleph=None):
    return str(aleph or os.environ.get("ALEPH") or DEFAULT_ALEPH)


def load_ast(path, aleph=None):
    result = subprocess.run(
        [aleph_binary(aleph), "ast", str(path)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout).strip())
    return json.loads(result.stdout)


def main(argv):
    if len(argv) != 3 or argv[1] not in ("to-prefix", "to-surface"):
        sys.stderr.write("usage: surface.py to-prefix FILE\n")
        sys.stderr.write("       surface.py to-surface FILE.aph\n")
        return 2
    try:
        with open(argv[2], encoding="utf-8") as source:
            text = source.read()
    except OSError as error:
        sys.stderr.write(str(error) + "\n")
        return 2
    if argv[1] == "to-surface":
        try:
            output = to_surface(text, load_ast(argv[2]))
        except (OSError, RuntimeError, ValueError) as error:
            sys.stderr.write(str(error) + "\n")
            return 1
        sys.stdout.write(output)
        return 0
    try:
        output = convert(text)
    except SurfaceError as error:
        payload = {
            "error": "surface syntax",
            "line": error.line,
            "col": error.col,
            "why": error.why,
        }
        sys.stderr.write(json.dumps(payload, separators=(",", ":")) + "\n")
        return 3
    sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
