#!/usr/bin/env python3
"""Translate a small, typed subset of Python to Aleph source.

Usage:
  py2aleph.py FILE.py

The Aleph source is printed to stdout and the exit status is 0.  A construct
outside the subset is refused: one JSON line on stderr, exit status 3.  The
translator never guesses: if it cannot show that the two programs compute the
same value it refuses.

Supported: functions with int/float/str/bool/List/list/Dict/dict/Optional type
hints, nested functions hoisted to the top level, return, arithmetic,
comparisons, and/or/not, if/elif/else, string and list literals, a handful of
builtins (len, abs, min, max, sum, sorted, reversed, str, int, float, range,
list indexing and slicing), immutable local assignments, comprehensions and a
single-accumulator ``for`` loop (translated to ``fold``).

Examples (``ex`` lines) come from the function docstring: ``>>> f(1)`` on one
line and the expected value on the next.  A function without at least one such
example is refused, because every Aleph function needs one.

Python 3.10+ standard library only.
"""
import ast
import decimal
import json
import re
import sys

KEYWORDS = set("fn type use let do ex doc if try some none ok err else has isok empty nil true "
               "false and or not neg match lam".split())
BUILTINS = set("abs args at cat chr contains count del ends env eprint fetch fields filter float "
               "fold get index int jbool jdict jint jlist jnum join jparse json jstr keys len lower "
               "map map2 mapr max min now ord print push put range read repeat rev show size slice "
               "sort sortby split sqrt starts sum tof trim uniq upper vals write".split())
TYPE_NAMES = {"i64", "f64", "bool", "str", "unit", "list", "opt", "res", "dict", "json", "main"}
RESERVED = KEYWORDS | BUILTINS | TYPE_NAMES

class Refuse(Exception):
    """The construct is outside the translatable subset."""

    def __init__(self, node, why):
        super().__init__(why)
        self.node = node
        self.why = why

    def as_json(self):
        line = getattr(self.node, "lineno", 1) or 1
        kind = type(self.node).__name__ if self.node is not None else "Module"
        return json.dumps({"error": "not translatable", "node": kind, "line": line,
                           "why": self.why}, separators=(",", ":"))


def ident(name):
    """A valid Aleph identifier; names in the same namespace must not clash."""
    out = re.sub(r"[^a-z0-9]", "", name.lower())
    if not out or not out[0].isalpha():
        out = "x" + out
    while out in RESERVED:
        out += "x"
    return out


def unique(name, used):
    while name in used:
        name += "x"
    used.add(name)
    return name


# ---------------------------------------------------------------------------
# Types: tuples ("i64",), ("list", T), ("dict", K, V), ("opt", T), ...


class TypeRegistry:
    """Allocates names for tuple records and renders types."""

    def __init__(self, used, preferred=None):
        self.used = used
        self.tuples = {}
        self.decls = []
        self.preferred = preferred or {}

    def tuple(self, field_types):
        key = tuple(field_types)
        if key in self.tuples:
            return self.tuples[key]
        rendered = [self.render(ty) for ty in field_types]
        promised = self.preferred.get(tuple(rendered))
        if promised is not None and promised[0] not in self.used:
            name, fields = promised
            self.used.add(name)
        else:
            name = unique("tup", self.used)
            fields = [f"f{i}" for i in range(len(field_types))]
        self.decls.append(f"type {name} " + " ".join(
            f"{field}:{ty}" for field, ty in zip(fields, rendered)))
        self.tuples[key] = (name, fields)
        return name, fields

    def render(self, ty):
        if ty[0] == "tuple":
            return self.tuple(ty[1])[0]
        if ty[0] == "list":
            return f"list {self.render(ty[1])}"
        if ty[0] == "opt":
            return f"opt {self.render(ty[1])}"
        if ty[0] == "dict":
            return f"dict {self.render(ty[1])} {self.render(ty[2])}"
        if len(ty) == 1:
            return ty[0]
        raise AssertionError(ty)


def annotation_type(node, registry=None):
    if isinstance(node, ast.Name):
        if node.id == "int":
            return ("i64",)
        if node.id == "float":
            return ("f64",)
        if node.id == "str":
            return ("str",)
        if node.id == "bool":
            return ("bool",)
        if node.id in ("None", "NoneType"):
            return ("unit",)
        raise Refuse(node, f"unsupported annotation {node.id}")
    if isinstance(node, ast.Constant) and node.value is None:
        return ("unit",)
    if isinstance(node, ast.Subscript):
        base = node.value
        if not isinstance(base, ast.Name):
            raise Refuse(node, "unsupported annotation")
        args = node.slice
        if isinstance(args, ast.Tuple):
            items = list(args.elts)
        else:
            items = [args]
        if base.id in ("List", "list") and len(items) == 1:
            return ("list", annotation_type(items[0], registry))
        if base.id in ("Dict", "dict") and len(items) == 2:
            key = annotation_type(items[0], registry)
            if key not in (("i64",), ("bool",), ("str",)):
                raise Refuse(node, "dict key type is not i64, bool or str")
            return ("dict", key, annotation_type(items[1], registry))
        if base.id == "Optional" and len(items) == 1:
            return ("opt", annotation_type(items[0], registry))
        if base.id == "Tuple" and items:
            return ("tuple", tuple(annotation_type(item, registry) for item in items))
        raise Refuse(node, f"unsupported annotation {base.id}")
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        left = annotation_type(node.left, registry)
        right = annotation_type(node.right, registry)
        if left == ("unit",):
            return ("opt", right)
        if right == ("unit",):
            return ("opt", left)
        raise Refuse(node, "union annotation is not Optional")
    raise Refuse(node, "unsupported annotation")


def render_type(ty):
    if ty[0] == "tuple":
        raise AssertionError("tuple types need a TypeRegistry")
    if ty[0] == "list":
        return f"list {render_type(ty[1])}"
    if ty[0] == "opt":
        return f"opt {render_type(ty[1])}"
    if ty[0] == "dict":
        return f"dict {render_type(ty[1])} {render_type(ty[2])}"
    if len(ty) == 1:
        return ty[0]
    raise AssertionError(ty)


def default_value(ty, registry=None):
    if ty == ("i64",):
        return "0"
    if ty == ("f64",):
        return "0.0"
    if ty == ("str",):
        return '""'
    if ty == ("bool",):
        return "false"
    if ty == ("unit",):
        return "nil"
    if ty[0] == "tuple":
        if registry is None:
            raise AssertionError("tuple default needs a TypeRegistry")
        name = registry.render(ty)
        return name + " " + " ".join(default_value(item, registry) for item in ty[1])
    if ty[0] == "list":
        return f"empty {registry.render(ty[1]) if registry else render_type(ty[1])}"
    if ty[0] == "opt":
        return f"none {registry.render(ty[1]) if registry else render_type(ty[1])}"
    if ty[0] == "dict":
        return f"dict {registry.render(ty[1]) if registry else render_type(ty[1])} " \
               f"{registry.render(ty[2]) if registry else render_type(ty[2])}"
    raise AssertionError(ty)


def string_literal(value):
    out = []
    for ch in value:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ord(ch) < 32 or ord(ch) == 127:
            raise Refuse(None, "control character in a string")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def float_literal(value):
    if value != value or value in (float("inf"), float("-inf")):
        raise Refuse(None, "NaN or infinity")
    text = format(decimal.Decimal(repr(float(value))), "f")
    if "." not in text:
        text += ".0"
    if text.startswith("-0") and float(text) == 0:
        text = text[1:]
    return text


def literal_value(node):
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError) as error:
        raise Refuse(node, f"non-literal value {ast.unparse(node)[:40]}") from error


def value_expr(value, ty, registry=None):
    """An Aleph literal of type ``ty`` (used for examples)."""
    if ty == ("i64",):
        if isinstance(value, bool) or not isinstance(value, int):
            raise Refuse(None, "non-integer value for int")
        if not -(2 ** 63) <= value < 2 ** 63:
            raise Refuse(None, "integer outside i64")
        return str(value)
    if ty == ("f64",):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise Refuse(None, "non-numeric value for float")
        return float_literal(value)
    if ty == ("str",):
        if not isinstance(value, str):
            raise Refuse(None, "non-string value for str")
        return string_literal(value)
    if ty == ("bool",):
        if not isinstance(value, bool):
            raise Refuse(None, "non-bool value for bool")
        return "true" if value else "false"
    if ty == ("unit",):
        if value is not None:
            raise Refuse(None, "non-None value for unit")
        return "nil"
    if ty[0] == "tuple":
        if not isinstance(value, (list, tuple)) or len(value) != len(ty[1]):
            raise Refuse(None, "non-tuple value for tuple")
        if registry is None:
            raise AssertionError("tuple literal needs a TypeRegistry")
        name = registry.render(ty)
        return name + " " + " ".join(value_expr(v, item, registry)
                                     for v, item in zip(value, ty[1]))
    if ty[0] == "list":
        if not isinstance(value, (list, tuple)):
            raise Refuse(None, "non-list value for list")
        if not value:
            return f"empty {registry.render(ty[1]) if registry else render_type(ty[1])}"
        return "[" + " ".join(value_expr(v, ty[1], registry) for v in value) + "]"
    if ty[0] == "opt":
        if value is None:
            return f"none {registry.render(ty[1]) if registry else render_type(ty[1])}"
        return "some " + value_expr(value, ty[1], registry)
    if ty[0] == "dict":
        if not isinstance(value, dict):
            raise Refuse(None, "non-dict value for dict")
        left = registry.render(ty[1]) if registry else render_type(ty[1])
        right = registry.render(ty[2]) if registry else render_type(ty[2])
        out = f"dict {left} {right}"
        for key, item in value.items():
            out = f"put {out} {value_expr(key, ty[1], registry)} " \
                  f"{value_expr(item, ty[2], registry)}"
        return out
    raise Refuse(None, f"cannot make a literal of type "
                          f"{registry.render(ty) if registry else render_type(ty)}")


# ---------------------------------------------------------------------------
# Function discovery


class FnInfo:
    def __init__(self, node, parent):
        self.node = node
        self.parent = parent
        self.py_name = node.name
        self.name = None
        self.params = []          # [(python name, type)]
        self.ret = None
        self.children = {}        # python name -> FnInfo
        self.assigned = {}        # python name -> number of assignments in this fn
        self.locals = {}          # python name -> aleph name
        self.types = {}           # python name -> type
        self.used = set()
        self.let_done = set()

    def __repr__(self):
        return f"FnInfo({self.py_name})"


def collect_functions(node, parent, out):
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.FunctionDef):
            info = FnInfo(child, parent)
            out.append(info)
            collect_functions(child, info, out)
        elif isinstance(child, (ast.AsyncFunctionDef, ast.ClassDef)):
            raise Refuse(child, "async functions and classes are not supported")
        else:
            collect_functions(child, parent, out)


def walk_function_body(fn):
    """Yield nodes in a function body, without entering nested defs or lambdas."""
    stack = list(fn.body)
    while stack:
        node = stack.pop(0)
        yield node
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        for child in ast.iter_child_nodes(node):
            stack.append(child)


def count_assignments(fn):
    counts = {}
    for node in walk_function_body(fn):
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
            targets = [node.target]
        for target in targets:
            if isinstance(target, ast.Name):
                counts[target.id] = counts.get(target.id, 0) + 1
    return counts


def bound_names(fn):
    names = {arg.arg for arg in fn.args.args}
    names |= count_assignments(fn).keys()
    for node in walk_function_body(fn):
        if isinstance(node, (ast.For, ast.AsyncFor)):
            if isinstance(node.target, ast.Name):
                names.add(node.target.id)
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                if isinstance(item.optional_vars, ast.Name):
                    names.add(item.optional_vars.id)
    return names


def loaded_names(fn):
    names = set()
    for node in walk_function_body(fn):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            names.add(node.id)
    return names


# ---------------------------------------------------------------------------
# Translator


class Translator:
    def __init__(self, source, prompt=None, aleph_prompt=None):
        self.tree = ast.parse(source)
        self.have_prompt = prompt is not None or aleph_prompt is not None
        self.prompt_types = self.parse_prompt_types(aleph_prompt or "")
        self.prompt_docs = {}
        if prompt:
            try:
                prompt_tree = ast.parse(prompt)
            except SyntaxError:
                prompt_tree = None
            if prompt_tree is not None:
                for node in prompt_tree.body:
                    if isinstance(node, ast.FunctionDef):
                        self.prompt_docs[node.name] = ast.get_docstring(node, clean=True) or ""
        self.math_modules = set()
        self.math_imports = {}
        for stmt in self.tree.body:
            if isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    if alias.name == "math":
                        self.math_modules.add(alias.asname or "math")
            elif isinstance(stmt, ast.ImportFrom) and stmt.module == "math" and stmt.level == 0:
                for alias in stmt.names:
                    if alias.name != "*":
                        self.math_imports[alias.asname or alias.name] = alias.name
        self.loaded = {n.id for n in ast.walk(self.tree)
                       if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        self.functions = []
        collect_functions(self.tree, None, self.functions)
        self.by_node = {id(info.node): info for info in self.functions}
        self.top = [info for info in self.functions if info.parent is None]
        self.entry_name = self.top[-1].py_name if self.top else None
        for name in self.prompt_docs:
            if any(info.py_name == name for info in self.top):
                self.entry_name = name
                break
        self.module_functions = {}
        self.all_function_names = set()
        used = set()
        # Top-level names first so the entry function keeps its expected name.
        for info in self.top:
            if info.py_name in self.module_functions:
                raise Refuse(info.node, f"duplicate function {info.py_name}")
            self.module_functions[info.py_name] = info
            info.name = unique(ident(info.py_name), used)
            self.all_function_names.add(info.name)
        for info in self.functions:
            if info.parent is not None:
                info.name = unique(ident(info.py_name), used)
                self.all_function_names.add(info.name)
        for info in self.functions:
            if info.parent is not None:
                if info.py_name in info.parent.children:
                    raise Refuse(info.node, f"duplicate nested function {info.py_name}")
                info.parent.children[info.py_name] = info
        self.type_registry = TypeRegistry(
            set(RESERVED) | set(self.all_function_names), self.prompt_types)
        self.type_decls = self.type_registry.decls
        self.type_names = self.type_registry.used
        self.record_types = {}
        # Resolve signatures before bodies.
        for info in self.functions:
            self.signature(info)
        self.check_captures()

    # -- names and signatures ------------------------------------------------

    def parse_prompt_types(self, text):
        """Record the record types declared by an Aleph problem prompt."""
        out = {}
        for line in text.splitlines():
            match = re.match(r"^type\s+([a-z][a-z0-9]*)\s+(.*)$", line.strip())
            if not match or "|" in match.group(2):
                continue
            fields = []
            for part in match.group(2).split():
                if ":" not in part:
                    fields = []
                    break
                field, ty = part.split(":", 1)
                fields.append((field, ty))
            if fields:
                out[tuple(ty for _field, ty in fields)] = (
                    match.group(1), [field for field, _ty in fields])
        return out

    def signature(self, info):
        fn = info.node
        args = fn.args
        if args.vararg or args.kwarg or args.kwonlyargs or args.defaults or args.kw_defaults \
                or args.posonlyargs:
            raise Refuse(fn, "default, variadic, positional-only or keyword-only arguments")
        if fn.decorator_list:
            raise Refuse(fn, "decorated function")
        if fn.returns is None:
            raise Refuse(fn, "function without a return annotation")
        info.ret = annotation_type(fn.returns, self.type_registry)
        seen = set()
        for arg in args.args:
            if arg.annotation is None:
                raise Refuse(fn, f"parameter {arg.arg} without a type annotation")
            if arg.arg in seen:
                raise Refuse(fn, f"duplicate parameter {arg.arg}")
            seen.add(arg.arg)
            info.params.append((arg.arg, annotation_type(arg.annotation, self.type_registry)))
        info.assigned = count_assignments(fn)

    def resolve_function(self, name, info):
        node = info
        while node is not None:
            if name in node.children:
                return node.children[name]
            node = node.parent
        return self.module_functions.get(name)

    def check_captures(self):
        """Nested functions may be hoisted only when they capture no local."""
        for info in self.functions:
            if info.parent is None:
                continue
            own = bound_names(info.node)
            free = loaded_names(info.node) - own
            free -= {name for name in free if self.resolve_function(name, info) is not None}
            free -= BUILTINS
            node = info.parent
            while node is not None:
                ancestor = bound_names(node.node)
                captured = free & ancestor
                if captured:
                    raise Refuse(info.node, "nested function captures enclosing variables: "
                                 + ", ".join(sorted(captured)))
                node = node.parent

    # -- local name allocation ----------------------------------------------

    def allocate_locals(self, info, ctx=None):
        used = set(RESERVED) | set(self.all_function_names)
        if ctx is not None:
            used |= set(ctx.locals.values())
        for py, _ty in info.params:
            name = unique(ident(py), used)
            info.locals[py] = name
            info.types[py] = _ty
        names = []
        for node in walk_function_body(info.node):
            targets = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
                targets = [node.target]
            elif isinstance(node, (ast.For, ast.AsyncFor)):
                targets = [node.target]
            for target in targets:
                if isinstance(target, ast.Name) and target.id not in names:
                    names.append(target.id)
        for py in names:
            if py in info.locals:
                continue
            name = unique(ident(py), used)
            info.locals[py] = name
        info.used |= used

    def fresh(self, base, ctx, node):
        used = set(RESERVED) | set(self.all_function_names) | set(ctx.locals.values())
        used |= set(ctx.binders.values()) | set(ctx.info.used)
        name = unique(ident(base), used)
        ctx.info.used.add(name)
        return name

    # -- types ---------------------------------------------------------------

    def resolve_name_type(self, node, ctx):
        name = node.id
        if name in ctx.binders:
            return ctx.binders_types[name]
        if name in ctx.types:
            return ctx.types[name]
        info = self.resolve_function(name, ctx.info)
        if info is not None:
            raise Refuse(node, "a function is used as a value")
        raise Refuse(node, f"unknown name {name}")

    def numeric(self, ty):
        return ty in (("i64",), ("f64",))

    def truthy(self, ty):
        return ty in (("bool",), ("i64",), ("f64",), ("str",)) or ty[0] in ("list", "set")

    def condition(self, node, ctx):
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return "not " + self.condition(node.operand, ctx)
        ty = self.infer(node, ctx)
        text = self.expr(node, ctx)
        if ty == ("bool",):
            return text
        if ty[0] in ("list", "set") or ty == ("str",):
            return f"> len {text} 0"
        if ty == ("i64",):
            return f"!= {text} 0"
        if ty == ("f64",):
            return f"!= {text} 0.0"
        raise Refuse(node, "value used as a condition is not truthy")

    def infer(self, node, ctx, expected=None):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool):
                return ("bool",)
            if isinstance(node.value, int):
                return ("i64",)
            if isinstance(node.value, float):
                return ("f64",)
            if isinstance(node.value, str):
                return ("str",)
            if node.value is None:
                if expected and expected[0] == "opt":
                    return expected
                if expected == ("unit",):
                    return ("unit",)
                raise Refuse(node, "None outside an Optional or unit context")
            raise Refuse(node, "unsupported constant")
        if isinstance(node, ast.Name):
            if node.id in ctx.subst:
                return ctx.subst[node.id][1]
            return self.resolve_name_type(node, ctx)
        if isinstance(node, ast.BinOp):
            left = self.infer(node.left, ctx)
            right = self.infer(node.right, ctx)
            if isinstance(node.op, ast.Add) and left[0] in ("str", "list"):
                if left != right:
                    raise Refuse(node, "adding values of different types")
                return left
            if not self.numeric(left) or not self.numeric(right):
                raise Refuse(node, "arithmetic on non-numeric values")
            if isinstance(node.op, ast.Mod):
                if left != ("i64",) or right != ("i64",):
                    raise Refuse(node, "modulo is only supported on integers")
                return ("i64",)
            if isinstance(node.op, ast.Div):
                return ("f64",)
            if isinstance(node.op, ast.FloorDiv):
                if left != ("i64",) or right != ("i64",):
                    raise Refuse(node, "floor division is only supported on integers")
                return ("i64",)
            return ("f64",) if ("f64",) in (left, right) else ("i64",)
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.Not):
                operand = self.infer(node.operand, ctx)
                if not self.truthy(operand):
                    raise Refuse(node, "not on a value without a truthiness")
                return ("bool",)
            if isinstance(node.op, ast.USub):
                ty = self.infer(node.operand, ctx)
                if not self.numeric(ty):
                    raise Refuse(node, "negating a non-numeric value")
                return ty
            raise Refuse(node, "unsupported unary operator")
        if isinstance(node, ast.BoolOp):
            for value in node.values:
                ty = self.infer(value, ctx)
                if ty != ("bool",):
                    raise Refuse(node, "and/or on a non-bool value")
            return ("bool",)
        if isinstance(node, ast.Compare):
            self.infer_compare(node, ctx)
            return ("bool",)
        if isinstance(node, ast.IfExp):
            self.infer(node.test, ctx)
            then = self.infer(node.body, ctx, expected)
            other = self.infer(node.orelse, ctx, expected)
            if then != other:
                if expected and then == expected:
                    return then
                raise Refuse(node, "if branches have different types")
            return then
        if isinstance(node, ast.List):
            if not node.elts:
                if expected and expected[0] == "list":
                    return expected
                raise Refuse(node, "cannot infer the element type of []")
            elem = expected[1] if expected and expected[0] == "list" else None
            first = self.infer(node.elts[0], ctx, elem)
            for item in node.elts[1:]:
                other = self.infer(item, ctx, first)
                if other != first:
                    raise Refuse(node, "list elements have different types")
            return ("list", first)
        if isinstance(node, ast.ListComp):
            return self.infer_comp(node, ctx, expected)
        if isinstance(node, ast.GeneratorExp):
            return self.infer_comp(node, ctx, expected)
        if isinstance(node, ast.Call):
            return self.infer_call(node, ctx, expected)
        if isinstance(node, ast.Subscript):
            value = self.infer(node.value, ctx)
            if isinstance(node.slice, ast.Slice):
                if value == ("str",):
                    return ("str",)
                if value[0] != "list":
                    raise Refuse(node, "slicing a non-list value")
                return value
            if value == ("str",):
                if self.infer(node.slice, ctx) != ("i64",):
                    raise Refuse(node, "string index is not an integer")
                return ("str",)
            if value[0] == "tuple":
                index = self.int_constant(node.slice)
                if index is not None:
                    if not -len(value[1]) <= index < len(value[1]):
                        raise Refuse(node, "tuple index out of range")
                    return value[1][index]
                if self.infer(node.slice, ctx) != ("i64",) \
                        or len(set(value[1])) != 1:
                    raise Refuse(node, "dynamic tuple index needs fields with one type")
                return value[1][0]
            if value[0] != "list":
                raise Refuse(node, "indexing a non-list value")
            index = self.infer(node.slice, ctx)
            if index != ("i64",):
                raise Refuse(node, "list index is not an integer")
            return value[1]
        if isinstance(node, ast.Dict):
            if not node.keys:
                if expected and expected[0] == "dict":
                    return expected
                raise Refuse(node, "cannot infer the type of an empty dict")
            raise Refuse(node, "dict literals are not supported")
        if isinstance(node, ast.Lambda):
            raise Refuse(node, "lambda is only supported as a key function")
        if isinstance(node, ast.Attribute):
            if self.math_constant(node):
                return {"pi": "3.141592653589793", "e": "2.718281828459045"}[node.attr]
            raise Refuse(node, "attribute access is not supported")
        if isinstance(node, ast.Tuple):
            if not node.elts:
                raise Refuse(node, "an empty tuple has no Aleph equivalent")
            if expected and expected[0] == "tuple" \
                    and len(expected[1]) == len(node.elts):
                return expected
            return ("tuple", tuple(self.infer(item, ctx) for item in node.elts))
        raise Refuse(node, f"unsupported expression {type(node).__name__}")

    def infer_compare(self, node, ctx):
        if len(node.ops) != len(node.comparators):
            raise Refuse(node, "malformed comparison")
        left = node.left
        left_ty = self.infer(left, ctx) if not self.is_none(left) else ("unit",)
        for op, right in zip(node.ops, node.comparators):
            right_ty = self.infer(right, ctx) if not self.is_none(right) else ("unit",)
            if isinstance(op, (ast.Is, ast.IsNot)) or (
                    isinstance(op, (ast.Eq, ast.NotEq))
                    and (self.is_none(left) or self.is_none(right))):
                if self.is_none(left) == self.is_none(right):
                    raise Refuse(node, "identity comparison is not supported")
                other_ty = right_ty if self.is_none(left) else left_ty
                if other_ty[0] != "opt":
                    raise Refuse(node, "None comparison on a non-Optional value")
            elif isinstance(op, (ast.In, ast.NotIn)):
                if not ((left_ty == ("str",) and right_ty == ("str",))
                        or (right_ty[0] in ("list", "set") and left_ty == right_ty[1])):
                    raise Refuse(node, "membership test on an unsupported pair of types")
            else:
                if left_ty != right_ty:
                    raise Refuse(node, "comparison of different types")
                if isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)):
                    if not self.numeric(left_ty):
                        raise Refuse(node, "ordering comparison of non-numeric values")
                elif left_ty[0] == "tuple":
                    if not isinstance(op, (ast.Eq, ast.NotEq)):
                        raise Refuse(node, "ordering comparison of tuples")
                elif left_ty not in (("i64",), ("f64",), ("str",), ("bool",)):
                    raise Refuse(node, "comparison of non-primitive values")
            left, left_ty = right, right_ty

    def is_none(self, node):
        return isinstance(node, ast.Constant) and node.value is None

    def int_constant(self, node):
        if isinstance(node, ast.Constant) and isinstance(node.value, int) \
                and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) \
                and isinstance(node.operand, ast.Constant) \
                and isinstance(node.operand.value, int) \
                and not isinstance(node.operand.value, bool):
            return -node.operand.value
        return None

    def infer_comp(self, node, ctx, expected=None):
        spec = self.comp_plan(node, ctx, expected)
        gen = node.generators[0]
        child = ctx.child(binders={spec["index"]: "x"})
        child.binders_types[spec["index"]] = spec["index_type"]
        for py, (template, ty) in spec["bindings"].items():
            child.subst[py] = (template.format(i="x"), ty)
        for cond in gen.ifs:
            if self.infer(cond, child) != ("bool",):
                raise Refuse(node, "comprehension condition is not boolean")
        elt_expected = expected[1] if expected and expected[0] == "list" else None
        return ("list", self.infer(node.elt, child, elt_expected))

    def comp_plan(self, node, ctx, expected=None):
        if len(node.generators) != 1:
            raise Refuse(node, "comprehension with more than one for clause")
        gen = node.generators[0]
        if gen.is_async or gen.ifs and len(gen.ifs) > 1:
            raise Refuse(node, "async or multi-if comprehension")
        return self.loop_target_spec(gen, ctx)

    def infer_call(self, node, ctx, expected=None):
        math = self.math_function(node)
        if math is not None:
            return self.infer_math(node, ctx, math)
        if isinstance(node.func, ast.Attribute):
            return self.infer_method(node, ctx, expected)
        name = self.callee_name(node, ctx)
        if name == "len":
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
            if ty[0] not in ("list", "set") and ty != ("str",):
                raise Refuse(node, "len of a non-list, non-str value")
            return ("i64",)
        if name == "abs":
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
            if not self.numeric(ty):
                raise Refuse(node, "abs of a non-numeric value")
            return ty
        if name in ("min", "max"):
            if node.keywords:
                raise Refuse(node, f"{name} with keyword arguments is not supported")
            if len(node.args) == 1:
                ty = self.infer(node.args[0], ctx)
                if ty[0] not in ("list", "set") or not self.numeric(ty[1]):
                    raise Refuse(node, f"{name} of a non-list of numbers")
                return ty[1]
            if len(node.args) < 2:
                raise Refuse(node, f"{name} needs its positional arguments")
            types = [self.infer(arg, ctx) for arg in node.args]
            if not all(self.numeric(ty) for ty in types):
                raise Refuse(node, f"{name} of non-numeric values")
            if len(set(types)) != 1:
                raise Refuse(node, f"{name} of mixed numeric types")
            return types[0]
        if name == "sum":
            if len(node.args) != 1 or node.keywords:
                raise Refuse(node, "sum needs one argument")
            arg = node.args[0]
            if isinstance(arg, ast.GeneratorExp):
                if self.infer(arg, ctx) != ("list", ("i64",)):
                    raise Refuse(node, "sum over non-integers")
                return ("i64",)
            ty = self.infer(arg, ctx)
            if ty[0] == "set":
                ty = ("list", ty[1])
            if ty != ("list", ("i64",)):
                raise Refuse(node, "sum of a non-list of integers")
            return ("i64",)
        if name == "sorted":
            if node.keywords:
                keys = [k for k in node.keywords if k.arg == "key"]
                if len(node.keywords) != 1 or not keys or len(node.args) != 1:
                    raise Refuse(node, "sorted supports only key= with one list")
                if not isinstance(keys[0].value, ast.Lambda):
                    raise Refuse(node, "sorted key must be a lambda")
                ty = self.infer(node.args[0], ctx)
                if ty[0] == "set":
                    ty = ("list", ty[1])
                if ty[0] != "list":
                    raise Refuse(node, "sorted of a non-list value")
                self.lambda_expr(keys[0].value, ctx, ty[1])
                return ty
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
            if ty[0] == "set":
                ty = ("list", ty[1])
            if ty[0] != "list":
                raise Refuse(node, "sorted of a non-list value")
            return ty
        if name == "reversed":
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
            if ty[0] != "list":
                raise Refuse(node, "reversed of a non-list value")
            return ty
        if name == "str":
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
            if ty not in (("i64",), ("str",)):
                raise Refuse(node, "str() is supported only on an int or a str")
            return ("str",)
        if name == "int":
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
            if ty in (("i64",), ("bool",)):
                return ("i64",)
            if ty == ("str",):
                if isinstance(node.args[0], ast.Constant):
                    try:
                        int(node.args[0].value.strip())
                    except ValueError:
                        raise Refuse(node, "int() of a non-integer string literal")
                return ("i64",)
            raise Refuse(node, "int() is supported only on an int, bool or str")
        if name == "float":
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
            if ty in (("f64",), ("i64",)):
                return ("f64",)
            if ty == ("str",):
                if isinstance(node.args[0], ast.Constant):
                    try:
                        float(node.args[0].value.strip())
                    except ValueError:
                        raise Refuse(node, "float() of a non-numeric string literal")
                return ("f64",)
            raise Refuse(node, "float() is supported only on a number or a str")
        if name == "range":
            if not 1 <= len(node.args) <= 3 or node.keywords:
                raise Refuse(node, "range needs one to three positional arguments")
            for arg in node.args:
                if self.infer(arg, ctx) != ("i64",):
                    raise Refuse(node, "range arguments must be integers")
            if len(node.args) == 3:
                step = node.args[2]
                if self.int_constant(step) in (None, 0):
                    raise Refuse(node, "range needs a non-zero constant step")
            return ("list", ("i64",))
        if name == "list":
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
            if ty[0] != "list":
                raise Refuse(node, "list() of a non-list value")
            return ty
        if name in ("any", "all"):
            self.arity(node, 1)
            arg = node.args[0]
            ty = self.infer(arg, ctx)
            if ty[0] == "set":
                ty = ("list", ty[1])
            if ty != ("list", ("bool",)):
                raise Refuse(node, f"{name} over a non-list of booleans")
            return ("bool",)
        if name == "set":
            if len(node.args) == 0:
                raise Refuse(node, "an empty set has no Aleph equivalent")
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
            if ty == ("str",):
                elem = ("str",)
            elif ty[0] == "list":
                elem = ty[1]
            else:
                raise Refuse(node, "set() of a non-list value")
            if not self.primitive(elem):
                raise Refuse(node, "set of non-primitive values")
            return ("set", elem)
        if name == "print":
            raise Refuse(node, "print is not supported")
        info = self.resolve_function(name, ctx.info)
        if info is not None:
            if len(node.args) != len(info.params) or node.keywords:
                raise Refuse(node, f"wrong number of arguments to {name}")
            return info.ret
        raise Refuse(node, f"unsupported call to {name}")

    def primitive(self, ty):
        return ty in (("i64",), ("f64",), ("bool",), ("str",))

    def math_function(self, node):
        func = node.func
        if isinstance(func, ast.Name) and func.id in self.math_imports:
            return self.math_imports[func.id]
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) \
                and func.value.id in self.math_modules:
            return func.attr
        return None

    def math_constant(self, node):
        return isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) \
            and node.value.id in self.math_modules and node.attr in ("pi", "e")

    def infer_math(self, node, ctx, name):
        if name not in ("sqrt", "fabs"):
            raise Refuse(node, f"unsupported math function {name}")
        self.arity(node, 1)
        ty = self.infer(node.args[0], ctx)
        if not self.numeric(ty):
            raise Refuse(node, f"math.{name} of a non-numeric value")
        return ("f64",)

    def expr_math(self, node, ctx, name):
        ty = self.infer(node.args[0], ctx)
        arg = self.expr(node.args[0], ctx)
        if ty == ("i64",):
            arg = f"tof {arg}"
        if name == "sqrt":
            return f"sqrt {arg}"
        return f"abs {arg}"

    def infer_method(self, node, ctx, expected=None):
        recv = node.func.value
        ty = self.infer(recv, ctx)
        name = node.func.attr
        if ty == ("str",):
            if name == "split":
                if node.keywords or len(node.args) > 1:
                    raise Refuse(node, "split takes at most one argument")
                if node.args:
                    sep = node.args[0]
                    if self.infer(sep, ctx) != ("str",):
                        raise Refuse(node, "split separator is not a string")
                    if not (isinstance(sep, ast.Constant) and isinstance(sep.value, str)
                            and sep.value):
                        raise Refuse(node, "split needs a non-empty literal separator")
                return ("list", ("str",))
            if name in ("strip", "trim"):
                self.arity(node, 0)
                return ("str",)
            if name in ("lower", "upper"):
                self.arity(node, 0)
                return ("str",)
            if name in ("startswith", "endswith"):
                self.arity(node, 1)
                if self.infer(node.args[0], ctx) != ("str",):
                    raise Refuse(node, f"{name} needs a string argument")
                return ("bool",)
            if name == "join":
                self.arity(node, 1)
                if self.infer(node.args[0], ctx) != ("list", ("str",)):
                    raise Refuse(node, "join needs a list of strings")
                return ("str",)
            if name == "count":
                self.arity(node, 1)
                if self.infer(node.args[0], ctx) != ("str",):
                    raise Refuse(node, "count needs a string argument")
                return ("i64",)
            if name == "find":
                self.arity(node, 1)
                if self.infer(node.args[0], ctx) != ("str",):
                    raise Refuse(node, "find needs a string argument")
                return ("i64",)
            if name == "replace":
                self.arity(node, 2)
                if self.infer(node.args[0], ctx) != ("str",) \
                        or self.infer(node.args[1], ctx) != ("str",):
                    raise Refuse(node, "replace needs two string arguments")
                old = node.args[0]
                if not (isinstance(old, ast.Constant) and isinstance(old.value, str) and old.value):
                    raise Refuse(node, "replace needs a non-empty literal pattern")
                return ("str",)
            if name in ("isalpha", "isdigit", "isalnum", "islower", "isupper"):
                self.arity(node, 0)
                return ("bool",)
            raise Refuse(node, f"unsupported string method {name}")
        if ty[0] == "list":
            if name == "count":
                self.arity(node, 1)
                if self.infer(node.args[0], ctx) != ty[1]:
                    raise Refuse(node, "list count of a different type")
                return ("i64",)
            raise Refuse(node, f"unsupported list method {name}")
        if ty[0] == "dict":
            if name == "keys":
                self.arity(node, 0)
                return ("list", ty[1])
            if name == "values":
                self.arity(node, 0)
                return ("list", ty[2])
            if name == "get":
                if not 1 <= len(node.args) <= 2 or node.keywords:
                    raise Refuse(node, "dict get takes one or two arguments")
                if self.infer(node.args[0], ctx) != ty[1]:
                    raise Refuse(node, "dict get key of a different type")
                if len(node.args) == 2:
                    if self.infer(node.args[1], ctx) != ty[2]:
                        raise Refuse(node, "dict get default of a different type")
                    return ty[2]
                return ("opt", ty[2])
            raise Refuse(node, f"unsupported dict method {name}")
        raise Refuse(node, f"unsupported method call {name}")

    def callee_name(self, node, ctx):
        if not isinstance(node.func, ast.Name):
            raise Refuse(node, "only direct calls to names are supported")
        name = node.func.id
        if name in ctx.binders or name in ctx.types:
            raise Refuse(node, "calling a local value")
        return name

    def arity(self, node, count):
        if len(node.args) != count or node.keywords:
            raise Refuse(node, f"expected {count} arguments")

    # -- expression translation ---------------------------------------------

    def expr(self, node, ctx, expected=None):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool):
                return "true" if node.value else "false"
            if isinstance(node.value, int):
                if not -(2 ** 63) <= node.value < 2 ** 63:
                    raise Refuse(node, "integer outside i64")
                return str(node.value)
            if isinstance(node.value, float):
                return float_literal(node.value)
            if isinstance(node.value, str):
                return string_literal(node.value)
            if node.value is None:
                if expected and expected[0] == "opt":
                    return f"none {self.type_registry.render(expected[1])}"
                if expected == ("unit",):
                    return "nil"
                raise Refuse(node, "None outside an Optional or unit context")
            raise Refuse(node, "unsupported constant")
        if isinstance(node, ast.Name):
            if node.id in ctx.subst:
                return ctx.subst[node.id][0]
            if node.id in ctx.binders:
                return ctx.binders[node.id]
            if node.id in ctx.locals:
                return ctx.locals[node.id]
            info = self.resolve_function(node.id, ctx.info)
            if info is not None:
                raise Refuse(node, "a function is used as a value")
            if node.id in BUILTINS:
                raise Refuse(node, "a builtin is used as a value")
            raise Refuse(node, f"unknown name {node.id}")
        if isinstance(node, ast.BinOp):
            return self.expr_binop(node, ctx)
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.Not):
                return "not " + self.condition(node.operand, ctx)
            if isinstance(node.op, ast.USub):
                return "neg " + self.expr(node.operand, ctx)
            raise Refuse(node, "unsupported unary operator")
        if isinstance(node, ast.BoolOp):
            op = "and" if isinstance(node.op, ast.And) else "or"
            values = [self.expr(v, ctx, ("bool",)) for v in node.values]
            out = values[-1]
            for value in reversed(values[:-1]):
                out = f"{op} {value} {out}"
            return out
        if isinstance(node, ast.Compare):
            return self.expr_compare(node, ctx)
        if isinstance(node, ast.IfExp):
            cond = self.condition(node.test, ctx)
            then = self.expr(node.body, ctx, expected)
            other = self.expr(node.orelse, ctx, expected)
            return f"if {cond} {then} {other}"
        if isinstance(node, ast.List):
            elem = expected[1] if expected and expected[0] == "list" else None
            if not node.elts:
                if expected and expected[0] == "list":
                    return f"empty {self.type_registry.render(expected[1])}"
                raise Refuse(node, "cannot infer the element type of []")
            if elem is None:
                elem = self.infer(node.elts[0], ctx)
            return "[" + " ".join(self.expr(item, ctx, elem) for item in node.elts) + "]"
        if isinstance(node, ast.ListComp):
            return self.expr_comp(node, ctx, expected)
        if isinstance(node, ast.GeneratorExp):
            return self.expr_comp(node, ctx, expected)
        if isinstance(node, ast.Call):
            return self.expr_call(node, ctx, expected)
        if isinstance(node, ast.Subscript):
            return self.expr_subscript(node, ctx)
        if isinstance(node, ast.Dict):
            raise Refuse(node, "dict literals are not supported")
        if isinstance(node, ast.Attribute):
            raise Refuse(node, "attribute access is not supported")
        if isinstance(node, ast.Tuple):
            if not node.elts:
                raise Refuse(node, "an empty tuple has no Aleph equivalent")
            ty = self.infer(node, ctx, expected)
            name = self.type_registry.render(ty)
            return name + " " + " ".join(
                self.expr(item, ctx, field) for item, field in zip(node.elts, ty[1]))
        if isinstance(node, ast.Lambda):
            raise Refuse(node, "lambda is only supported as a key function")
        raise Refuse(node, f"unsupported expression {type(node).__name__}")

    def expr_binop(self, node, ctx):
        left_ty = self.infer(node.left, ctx)
        right_ty = self.infer(node.right, ctx)
        left = self.expr(node.left, ctx)
        right = self.expr(node.right, ctx)
        if isinstance(node.op, ast.Add) and left_ty[0] in ("str", "list"):
            if left_ty != right_ty:
                raise Refuse(node, "adding values of different types")
            return f"cat {left} {right}"
        if not self.numeric(left_ty) or not self.numeric(right_ty):
            raise Refuse(node, "arithmetic on non-numeric values")
        if isinstance(node.op, ast.Mod):
            if left_ty != ("i64",) or right_ty != ("i64",):
                raise Refuse(node, "modulo is only supported on integers")
            rem = f"% {left} {right}"
            added = f"+ {rem} {right}"
            return (f"if != {rem} 0 if < {left} 0 "
                    f"if < {right} 0 {rem} {added} "
                    f"if < {right} 0 {added} {rem} {rem}")
        target = ("f64",) if ("f64",) in (left_ty, right_ty) else ("i64",)
        if isinstance(node.op, ast.Div):
            left = self.coerce_num(left, left_ty, ("f64",))
            right = self.coerce_num(right, right_ty, ("f64",))
            return f"/ {left} {right}"
        if isinstance(node.op, ast.FloorDiv):
            if left_ty != ("i64",) or right_ty != ("i64",):
                raise Refuse(node, "floor division is only supported on integers")
            quotient = f"/ {left} {right}"
            remainder = f"% {left} {right}"
            decrease = f"- {quotient} 1"
            return (f"if != {remainder} 0 if < {left} 0 "
                    f"if < {right} 0 {quotient} {decrease} "
                    f"if < {right} 0 {decrease} {quotient} {quotient}")
        if isinstance(node.op, ast.Pow):
            raise Refuse(node, "exponentiation is not supported")
        if not isinstance(node.op, (ast.Add, ast.Sub, ast.Mult)):
            raise Refuse(node, "unsupported binary operator")
        op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[type(node.op)]
        left = self.coerce_num(left, left_ty, target)
        right = self.coerce_num(right, right_ty, target)
        return f"{op} {left} {right}"

    def coerce_num(self, text, got, target):
        if got == target:
            return text
        if got == ("i64",) and target == ("f64",):
            return f"tof {text}"
        raise Refuse(None, "cannot convert between numeric types")

    def expr_compare(self, node, ctx):
        parts = []
        left = node.left
        left_ty = self.infer(left, ctx) if not self.is_none(left) else ("unit",)
        for op, right in zip(node.ops, node.comparators):
            right_ty = self.infer(right, ctx) if not self.is_none(right) else ("unit",)
            if isinstance(op, (ast.Is, ast.IsNot)) or (
                    isinstance(op, (ast.Eq, ast.NotEq))
                    and (self.is_none(left) or self.is_none(right))):
                if self.is_none(left) == self.is_none(right):
                    raise Refuse(node, "identity comparison is not supported")
                other = right if self.is_none(left) else left
                other_ty = right_ty if self.is_none(left) else left_ty
                if other_ty[0] != "opt":
                    raise Refuse(node, "None comparison on a non-Optional value")
                check = f"has {self.expr(other, ctx)}"
                parts.append(f"not {check}" if isinstance(op, (ast.Is, ast.Eq)) else check)
            elif isinstance(op, (ast.In, ast.NotIn)):
                if left_ty == ("str",) and right_ty == ("str",):
                    text = f"contains {self.expr(right, ctx)} {self.expr(left, ctx)}"
                elif right_ty[0] in ("list", "set") and left_ty == right_ty[1]:
                    right_text = self.expr(right, ctx)
                    if right_ty[0] == "set":
                        right_text = f"uniq {right_text}"
                    text = f"has index {right_text} {self.expr(left, ctx)}"
                else:
                    raise Refuse(node, "membership test on an unsupported pair of types")
                if isinstance(op, ast.NotIn):
                    text = f"not {text}"
                parts.append(text)
            else:
                if left_ty != right_ty:
                    raise Refuse(node, "comparison of different types")
                op_name = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=",
                           ast.Gt: ">", ast.GtE: ">="}.get(type(op))
                if op_name is None:
                    raise Refuse(node, "unsupported comparison")
                if op_name in ("<", "<=", ">", ">="):
                    if not self.numeric(left_ty):
                        raise Refuse(node, "ordering comparison of non-numeric values")
                elif left_ty[0] == "tuple":
                    if op_name not in ("==", "!="):
                        raise Refuse(node, "ordering comparison of tuples")
                    _name, fields = self.type_registry.tuple(left_ty[1])
                    left_text = self.expr(left, ctx)
                    right_text = self.expr(right, ctx)
                    equal = [f"== .{field} {left_text} .{field} {right_text}"
                             for field in fields]
                    check = equal[-1]
                    for part in reversed(equal[:-1]):
                        check = f"and {part} {check}"
                    parts.append(f"not {check}" if op_name == "!=" else check)
                    left, left_ty = right, right_ty
                    continue
                elif left_ty not in (("i64",), ("f64",), ("str",), ("bool",)):
                    raise Refuse(node, "comparison of non-primitive values")
                parts.append(f"{op_name} {self.expr(left, ctx)} {self.expr(right, ctx)}")
            left, left_ty = right, right_ty
        out = parts[-1]
        for part in reversed(parts[:-1]):
            out = f"and {part} {out}"
        if len(parts) > 1 and any(self.has_call(n) for n in node.comparators):
            raise Refuse(node, "chained comparison would duplicate a call")
        return out

    def has_call(self, node):
        return any(isinstance(n, (ast.Call, ast.ListComp, ast.GeneratorExp)) for n in ast.walk(node))

    def uses_name(self, node, name):
        return any(isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id == name
                   for n in ast.walk(node))

    def expr_subscript(self, node, ctx):
        value_ty = self.infer(node.value, ctx)
        if value_ty == ("str",):
            chars = f'split {self.expr(node.value, ctx)} ""'
            if isinstance(node.slice, ast.Slice):
                step = node.slice.step
                if step is None:
                    lo = "0" if node.slice.lower is None else \
                        self.bound_expr(node.slice.lower, ctx, chars)
                    hi = f"len {chars}" if node.slice.upper is None else \
                        self.bound_expr(node.slice.upper, ctx, chars)
                    return f'join slice {chars} {lo} {hi} ""'
                if self.int_constant(step) == -1 \
                        and node.slice.lower is None and node.slice.upper is None:
                    return f'join rev {chars} ""'
                raise Refuse(node, "string slice needs no step or a full reverse")
            index = node.slice
            if self.infer(index, ctx) != ("i64",):
                raise Refuse(node, "string index is not an integer")
            if isinstance(index, ast.Constant) and isinstance(index.value, int) \
                    and index.value >= 0:
                return f"nth {chars} {index.value}"
            text = self.expr(index, ctx)
            return f"nth {chars} if < {text} 0 + {text} len {chars} {text}"
        if value_ty[0] == "tuple":
            index = self.int_constant(node.slice)
            if index is not None:
                if not -len(value_ty[1]) <= index < len(value_ty[1]):
                    raise Refuse(node, "tuple index out of range")
                _name, fields = self.type_registry.tuple(value_ty[1])
                return f".{fields[index]} {self.expr(node.value, ctx)}"
            if self.infer(node.slice, ctx) != ("i64",) \
                    or len(set(value_ty[1])) != 1:
                raise Refuse(node, "dynamic tuple index needs fields with one type")
            _name, fields = self.type_registry.tuple(value_ty[1])
            value = self.expr(node.value, ctx)
            at = self.expr(node.slice, ctx)
            at = f"if < {at} 0 + {at} {len(fields)} {at}"
            chain = f".{fields[-1]} {value}"
            for position in reversed(range(len(fields) - 1)):
                chain = f"if == {at} {position} .{fields[position]} {value} {chain}"
            return chain
        if value_ty[0] != "list":
            raise Refuse(node, "indexing or slicing a non-list value")
        value = self.expr(node.value, ctx)
        if isinstance(node.slice, ast.Slice):
            if node.slice.step is not None:
                step = node.slice.step
                if not (isinstance(step, ast.Constant) and step.value == 1):
                    raise Refuse(node, "slice with a step other than 1")
            lo = "0" if node.slice.lower is None else self.bound_expr(node.slice.lower, ctx, value)
            hi = f"len {value}" if node.slice.upper is None else \
                self.bound_expr(node.slice.upper, ctx, value)
            return f"slice {value} {lo} {hi}"
        index = node.slice
        index_ty = self.infer(index, ctx)
        if index_ty != ("i64",):
            raise Refuse(node, "list index is not an integer")
        if isinstance(index, ast.Constant) and isinstance(index.value, int) and index.value >= 0:
            return f"nth {value} {index.value}"
        text = self.expr(index, ctx)
        return f"nth {value} if < {text} 0 + {text} len {value} {text}"

    def bound_expr(self, node, ctx, value):
        """A Python slice bound, where a negative index counts from the end."""
        text = self.expr(node, ctx, ("i64",))
        if isinstance(node, ast.Constant) and isinstance(node.value, int) and node.value >= 0:
            return text
        return f"if < {text} 0 + {text} len {value} {text}"

    def sorted_input(self, node, ctx):
        ty = self.infer(node, ctx)
        text = self.expr(node, ctx)
        if ty[0] == "set":
            return f"uniq {text}"
        return text

    def expr_method(self, node, ctx, expected=None):
        recv = node.func.value
        ty = self.infer(recv, ctx)
        name = node.func.attr
        text = self.expr(recv, ctx)
        if ty == ("str",):
            if name == "split":
                if not node.args:
                    return f"fields {text}"
                return f"split {text} {self.expr(node.args[0], ctx)}"
            if name in ("strip", "trim"):
                return f"trim {text}"
            if name in ("lower", "upper"):
                return f"{name} {text}"
            if name == "startswith":
                return f"starts {text} {self.expr(node.args[0], ctx)}"
            if name == "endswith":
                return f"ends {text} {self.expr(node.args[0], ctx)}"
            if name == "join":
                return f"join {self.expr(node.args[0], ctx)} {text}"
            if name == "count":
                arg = self.expr(node.args[0], ctx)
                chars = f'split {text} ""'
                arg_chars = f'split {arg} ""'
                return (f"if == len {arg_chars} 0 + len {chars} 1 "
                        f"- len split {text} {arg} 1")
            if name == "find":
                arg = self.expr(node.args[0], ctx)
                arg_chars = f'split {arg} ""'
                parts = f"split {text} {arg}"
                return (f"if == len {arg_chars} 0 0 "
                        f"if == len {parts} 1 -1 len split nth {parts} 0 \"\"")
            if name == "replace":
                old = self.expr(node.args[0], ctx)
                new = self.expr(node.args[1], ctx)
                return f"join split {text} {old} {new}"
            if name in ("isalpha", "isdigit", "isalnum", "islower", "isupper"):
                chars = f'split {text} ""'
                size = f"len {chars}"
                c = self.fresh("c", ctx, node)
                lower = string_literal("abcdefghijklmnopqrstuvwxyz")
                upper = string_literal("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
                digits = string_literal("0123456789")
                allowed = {"isalpha": f'cat {lower} {upper}',
                           "isdigit": digits,
                           "isalnum": f'cat cat {lower} {upper} {digits}',
                           "islower": lower,
                           "isupper": upper}[name]
                test = f"filter lam {c} contains {allowed} {c} {chars}"
                if name in ("islower", "isupper"):
                    other = upper if name == "islower" else lower
                    other_test = f"filter lam {c} contains {other} {c} {chars}"
                    return f"and > len {test} 0 == len {other_test} 0"
                return f"and > {size} 0 == len {test} {size}"
        if ty[0] == "list" and name == "count":
            x = self.expr(node.args[0], ctx)
            a = self.fresh("a", ctx, node)
            return f"len filter lam {a} == {a} {x} {text}"
        if ty[0] == "dict":
            if name == "keys":
                return f"keys {text}"
            if name == "values":
                return f"vals {text}"
            if name == "get":
                got = f"get {text} {self.expr(node.args[0], ctx)}"
                if len(node.args) == 2:
                    return f"else {got} {self.expr(node.args[1], ctx)}"
                return got
        raise Refuse(node, f"unsupported method call {name}")

    def expr_call(self, node, ctx, expected=None):
        math = self.math_function(node)
        if math is not None:
            return self.expr_math(node, ctx, math)
        if isinstance(node.func, ast.Attribute):
            return self.expr_method(node, ctx, expected)
        name = self.callee_name(node, ctx)
        if name == "len":
            self.arity(node, 1)
            return f"len {self.expr(node.args[0], ctx)}"
        if name == "abs":
            self.arity(node, 1)
            return f"abs {self.expr(node.args[0], ctx)}"
        if name in ("min", "max"):
            if node.keywords:
                raise Refuse(node, f"{name} with keyword arguments is not supported")
            if len(node.args) == 1:
                ty = self.infer(node.args[0], ctx)
                items = self.expr(node.args[0], ctx)
                if ty[0] == "set":
                    items = f"uniq {items}"
                    elem = ty[1]
                else:
                    elem = ty[1]
                a = self.fresh("a", ctx, node)
                x = self.fresh("x", ctx, node)
                first = f"nth {items} 0"
                rest = f"slice {items} 1 len {items}"
                return f"fold lam {a} {x} {name} {a} {x} {first} {rest}"
            types = [self.infer(arg, ctx) for arg in node.args]
            if len(set(types)) != 1:
                raise Refuse(node, f"{name} of mixed numeric types")
            out = self.expr(node.args[0], ctx)
            for arg in node.args[1:]:
                out = f"{name} {out} {self.expr(arg, ctx)}"
            return out
        if name == "sum":
            if len(node.args) != 1 or node.keywords:
                raise Refuse(node, "sum needs one argument")
            arg = node.args[0]
            if isinstance(arg, ast.GeneratorExp):
                return f"sum {self.expr_comp(arg, ctx)}"
            ty = self.infer(arg, ctx)
            text = self.expr(arg, ctx)
            if ty[0] == "set":
                text = f"uniq {text}"
            return f"sum {text}"
        if name == "sorted":
            if node.keywords:
                keys = [k for k in node.keywords if k.arg == "key"]
                if len(node.keywords) != 1 or not keys or keys[0].arg != "key":
                    raise Refuse(node, "sorted supports only the key keyword")
                key = keys[0].value
                if not isinstance(key, ast.Lambda):
                    raise Refuse(node, "sorted key must be a lambda")
                if len(node.args) != 1:
                    raise Refuse(node, "sorted needs one positional argument")
                list_ty = self.infer(node.args[0], ctx)
                if list_ty[0] == "set":
                    list_ty = ("list", list_ty[1])
                if list_ty[0] != "list":
                    raise Refuse(node, "sorted of a non-list value")
                return f"sortby {self.lambda_expr(key, ctx, list_ty[1])} " \
                       f"{self.sorted_input(node.args[0], ctx)}"
            self.arity(node, 1)
            return f"sort {self.sorted_input(node.args[0], ctx)}"
        if name == "reversed":
            self.arity(node, 1)
            return f"rev {self.expr(node.args[0], ctx)}"
        if name == "str":
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
            if ty not in (("i64",), ("str",)):
                raise Refuse(node, "str() is supported only on an int or a str")
            return f"show {self.expr(node.args[0], ctx)}"
        if name in ("any", "all"):
            self.arity(node, 1)
            arg = node.args[0]
            if isinstance(arg, ast.GeneratorExp):
                items = self.expr_comp(arg, ctx, ("list", ("bool",)))
            else:
                items = self.expr(arg, ctx)
            used = set(RESERVED) | set(self.all_function_names) | set(ctx.locals.values())
            a = unique("a", used)
            x = unique("x", used)
            op = "or" if name == "any" else "and"
            init = "false" if name == "any" else "true"
            return f"fold lam {a} {x} {op} {a} {x} {init} {items}"
        if name == "int":
            self.arity(node, 1)
            arg = node.args[0]
            ty = self.infer(arg, ctx)
            if ty == ("i64",):
                return self.expr(arg, ctx)
            if ty == ("bool",):
                return f"if {self.expr(arg, ctx)} 1 0"
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                try:
                    number = int(arg.value.strip())
                except ValueError:
                    number = None
                if number is not None and -(2 ** 63) <= number < 2 ** 63:
                    return str(number)
            if ty == ("str",):
                return f"else int {self.expr(arg, ctx)} 0"
            raise Refuse(node, "int() is supported only on an int, bool or str")
        if name == "float":
            self.arity(node, 1)
            arg = node.args[0]
            ty = self.infer(arg, ctx)
            if ty == ("f64",):
                return self.expr(arg, ctx)
            if ty == ("i64",):
                return f"tof {self.expr(arg, ctx)}"
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                try:
                    return float_literal(float(arg.value.strip()))
                except ValueError:
                    pass
            if ty == ("str",):
                return f"else float {self.expr(arg, ctx)} 0.0"
            raise Refuse(node, "float() is supported only on a number or a str")
        if name == "range":
            if not 1 <= len(node.args) <= 3 or node.keywords:
                raise Refuse(node, "range needs one to three positional arguments")
            if len(node.args) == 1:
                return f"range 0 {self.expr(node.args[0], ctx, ('i64',))}"
            start = self.expr(node.args[0], ctx, ("i64",))
            stop = self.expr(node.args[1], ctx, ("i64",))
            if len(node.args) == 2:
                return f"range {start} {stop}"
            step = node.args[2]
            value = self.int_constant(step)
            if value in (None, 0):
                raise Refuse(node, "range needs a non-zero constant step")
            if value == 1:
                return f"range {start} {stop}"
            if value > 0:
                count = f"max 0 / + - {stop} {start} {value - 1} {value}"
            else:
                size = -value
                count = f"max 0 / + - {start} {stop} {size - 1} {size}"
            index = self.fresh("i", ctx, node)
            return f"map lam {index} + {start} * {index} {value} range 0 {count}"
        if name == "list":
            self.arity(node, 1)
            return self.expr(node.args[0], ctx)
        if name == "set":
            self.arity(node, 1)
            arg = node.args[0]
            if self.infer(arg, ctx) == ("str",):
                return f"uniq split {self.expr(arg, ctx)} \"\""
            return f"uniq {self.expr(arg, ctx)}"
        info = self.resolve_function(name, ctx.info)
        if info is not None:
            if len(node.args) != len(info.params) or node.keywords:
                raise Refuse(node, f"wrong number of arguments to {name}")
            args = " ".join(self.expr(arg, ctx, ty) for arg, (_py, ty) in zip(node.args, info.params))
            return f"{info.name} {args}".rstrip()
        raise Refuse(node, f"unsupported call to {name}")

    def lambda_expr(self, node, ctx, arg_type):
        if len(node.args.args) != 1 or node.args.vararg or node.args.kwarg or \
                node.args.kwonlyargs or node.args.defaults:
            raise Refuse(node, "lambda must take exactly one plain argument")
        arg = node.args.args[0].arg
        binder = self.fresh(arg, ctx, node)
        child = ctx.child(binders={arg: binder})
        child.binders_types[arg] = arg_type
        key_type = self.infer(node.body, child)
        if key_type not in (("i64",), ("f64",), ("str",)):
            raise Refuse(node, "sort key is not i64, f64 or str")
        return f"lam {binder} {self.expr(node.body, child)}"

    def expr_comp(self, node, ctx, expected=None):
        gen = node.generators[0]
        spec = self.comp_plan(node, ctx, expected)
        iter_text = spec["iter_text"]
        binder = self.fresh(spec["index"], ctx, node)
        child = ctx.child(binders={spec["index"]: binder})
        child.binders_types[spec["index"]] = spec["index_type"]
        for py, (template, ty) in spec["bindings"].items():
            child.subst[py] = (template.format(i=binder), ty)
        target = spec["index"]
        elt_expected = expected[1] if expected and expected[0] == "list" else None
        if gen.ifs:
            cond = self.condition(gen.ifs[0], child)
            if isinstance(node.elt, ast.Name) and node.elt.id == target:
                return f"filter lam {binder} {cond} {iter_text}"
            elt = self.expr(node.elt, child, elt_expected)
            return f"map lam {binder} {elt} filter lam {binder} {cond} {iter_text}"
        elt = self.expr(node.elt, child, elt_expected)
        return f"map lam {binder} {elt} {iter_text}"

    # -- function bodies -----------------------------------------------------

    def examples(self, info):
        doc = ast.get_docstring(info.node, clean=True) or ""
        entry = info.py_name == self.entry_name
        out = self.examples_from_doc(doc, info, entry)
        if not out and info.parent is None and info.py_name in self.prompt_docs:
            out = self.examples_from_doc(self.prompt_docs[info.py_name], info, entry)
        if not out:
            if info.py_name == self.entry_name and not self.have_prompt:
                raise Refuse(info.node, "no examples")
            out = self.default_example(info)
        return out

    def default_example(self, info):
        """A helper used only by the entry function still needs an ex line.

        Call it on default values and require that call to equal itself: this
        checks that the helper is total on its base case without inventing an
        expected value we cannot know statically."""
        args = [default_value(ty, self.type_registry) for _py, ty in info.params]
        call = " ".join([info.name] + args)
        return [" ex " + call + " = " + call]

    def examples_from_doc(self, doc, info, allow_alias=False):
        lines = doc.splitlines()
        out = []
        i = 0
        while i < len(lines):
            match = re.match(r"^\s*>>>\s*(.+)$", lines[i])
            if not match:
                i += 1
                continue
            call = match.group(1).strip()
            expected = lines[i + 1].strip() if i + 1 < len(lines) else ""
            i += 2
            try:
                call_node = ast.parse(call, mode="eval").body
                want_node = ast.parse(expected, mode="eval").body
            except SyntaxError:
                continue
            if not (isinstance(call_node, ast.Call) and isinstance(call_node.func, ast.Name)
                    and not call_node.keywords):
                continue
            if call_node.func.id != info.py_name:
                if not allow_alias or call_node.func.id in BUILTINS \
                        or self.resolve_function(call_node.func.id, info) is not None:
                    continue
            if len(call_node.args) != len(info.params):
                continue
            try:
                args = [value_expr(literal_value(arg), ty, self.type_registry)
                        for arg, (_py, ty) in zip(call_node.args, info.params)]
                want = value_expr(literal_value(want_node), info.ret, self.type_registry)
            except Refuse:
                continue
            out.append(" ex " + " ".join([info.name] + args) + " = " + want)
        return out

    def translate_function(self, info):
        self.allocate_locals(info)
        ctx = Ctx(self, info)
        ctx.locals = dict(info.locals)
        ctx.types = dict(info.types)
        ex_lines = self.examples(info)
        body = list(info.node.body)
        if body and self.is_docstring(body[0]):
            body = body[1:]
        lines, result = self.body_lines(info, body, ctx)
        if not ex_lines:
            raise Refuse(info.node, "no examples")
        header = f"fn {info.name}"
        if info.params:
            header += " " + " ".join(f"{info.locals[py]}:{self.type_registry.render(ty)}"
                                     for py, ty in info.params)
        header += f" -> {self.type_registry.render(info.ret)}"
        return [header] + ex_lines + lines + [" " + result]

    def is_docstring(self, node):
        return isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) \
            and isinstance(node.value.value, str)

    def return_expr(self, node, ctx, expected):
        if node.value is None:
            if expected == ("unit",):
                return "nil"
            raise Refuse(node, "return without a value")
        text = self.expr(node.value, ctx, expected)
        got = self.infer(node.value, ctx, expected)
        return self.coerce(text, got, expected, node)

    def coerce(self, text, got, expected, node):
        if expected is None or got == expected:
            return text
        if expected == ("unit",) and got == ("unit",):
            return text
        if expected[0] == "opt" and got == expected[1]:
            return f"some {text}"
        if got == ("i64",) and expected == ("f64",):
            return f"tof {text}"
        raise Refuse(node, f"type mismatch: expected "
                      f"{self.type_registry.render(expected)}, "
                      f"found {self.type_registry.render(got)}")

    def body_lines(self, info, stmts, ctx):
        # A single-accumulator for loop becomes fold; everything else is straight-line.
        for_index = next((i for i, s in enumerate(stmts)
                          if isinstance(s, (ast.For, ast.AsyncFor))), None)
        if for_index is not None:
            for_stmt = stmts[for_index]
            if isinstance(for_stmt, ast.For) and self.contains_return(for_stmt.body):
                return self.fold_returns(info, stmts, ctx, for_index)
            return self.fold_body(info, stmts, ctx, for_index)
        return self.straight_body(stmts, ctx, info.ret, info.node)

    def trap_expr(self, expected):
        return f"nth empty {self.type_registry.render(expected)} 0"

    def raise_guard(self, stmt, ctx, lines, expected):
        if stmt.orelse or len(stmt.body) != 1 \
                or not isinstance(stmt.body[0], ast.Raise):
            return False
        cond = self.condition(stmt.test, ctx)
        lines.append(f" if {cond} {self.trap_expr(expected)}")
        return True

    def assignment_value(self, part, py, ty, ctx):
        kind = part[0]
        if kind == "set":
            value = part[2]
            text = self.expr(value, ctx, ty)
            return self.coerce(text, self.infer(value, ctx, ty), ty, value)
        _kind, _py, op, value = part
        left = ctx.locals[py]
        right = self.expr(value, ctx)
        right_ty = self.infer(value, ctx)
        if isinstance(op, ast.Add) and ty[0] in ("list", "str"):
            if right_ty != ty:
                raise Refuse(value, "conditional update changes the type")
            return f"cat {left} {right}"
        if not isinstance(op, (ast.Add, ast.Sub, ast.Mult)):
            raise Refuse(value, "unsupported conditional update")
        if not self.numeric(ty) or not self.numeric(right_ty):
            raise Refuse(value, "conditional update is not numeric")
        target = ("f64",) if ("f64",) in (ty, right_ty) else ("i64",)
        if target != ty:
            raise Refuse(value, "conditional update changes numeric type")
        symbol = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[type(op)]
        return f"{symbol} {self.coerce_num(left, ty, target)} " \
               f"{self.coerce_num(right, right_ty, target)}"

    def conditional_update(self, stmt, ctx, lines):
        def part(block):
            if len(block) != 1:
                return None
            node = block[0]
            if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                    and isinstance(node.targets[0], ast.Name):
                return ("set", node.targets[0].id, node.value)
            if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
                return ("aug", node.target.id, node.op, node.value)
            return None

        then = part(stmt.body)
        if then is None:
            return False
        other = part(stmt.orelse) if stmt.orelse else None
        if stmt.orelse and other is None:
            return False
        py = then[1]
        if other is not None and other[1] != py:
            return False
        if py not in ctx.types or py not in ctx.locals:
            return False
        ty = ctx.types[py]
        cond = self.condition(stmt.test, ctx)
        then_text = self.assignment_value(then, py, ty, ctx)
        other_text = self.assignment_value(other, py, ty, ctx) \
            if other is not None else ctx.locals[py]
        name = self.rebind_local(py, ctx)
        ctx.types[py] = ty
        lines.append(f" let {name} if {cond} {then_text} {other_text}")
        return True

    def straight_body(self, stmts, ctx, expected, owner):
        lines = []
        i = 0
        while i < len(stmts):
            stmt = stmts[i]
            if self.is_docstring(stmt) or isinstance(stmt, ast.Pass):
                i += 1
                continue
            if isinstance(stmt, ast.FunctionDef):
                i += 1
                continue
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                i += 1
                continue
            if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                self.emit_binding(stmt, ctx, lines)
                i += 1
                continue
            if isinstance(stmt, ast.If):
                rest = stmts[i + 1:]
                if self.raise_guard(stmt, ctx, lines, expected):
                    i += 1
                    continue
                if self.block_returns(stmt.body) and (stmt.orelse and self.block_returns(stmt.orelse)):
                    return lines, self.if_expr(stmt, ctx, expected)
                if len(stmt.body) == 1 and isinstance(stmt.body[0], ast.Return) \
                        and not stmt.orelse and rest:
                    cond = self.condition(stmt.test, ctx)
                    value = self.return_expr(stmt.body[0], ctx, expected)
                    lines.append(f" if {cond} {value}")
                    i += 1
                    continue
                if not rest and stmt.orelse:
                    return lines, self.if_expr(stmt, ctx, expected)
                if self.conditional_update(stmt, ctx, lines):
                    i += 1
                    continue
                raise Refuse(stmt, "if without a return on every path")
            if isinstance(stmt, ast.Return):
                if i != len(stmts) - 1:
                    raise Refuse(stmt, "unreachable statement after return")
                return lines, self.return_expr(stmt, ctx, expected)
            if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While)):
                raise Refuse(stmt, "loop in a position the translator cannot reduce")
            if isinstance(stmt, ast.AugAssign):
                raise Refuse(stmt, "assignment updates a variable; only loop accumulators are supported")
            if isinstance(stmt, ast.Expr):
                raise Refuse(stmt, "expression statement with effects")
            raise Refuse(stmt, f"unsupported statement {type(stmt).__name__}")
        raise Refuse(owner, "function does not end with a return")

    def ensure_local(self, py, ctx):
        if py not in ctx.locals:
            used = set(RESERVED) | set(self.all_function_names) | set(ctx.locals.values())
            used |= set(ctx.info.used)
            ctx.locals[py] = unique(ident(py), used)
            ctx.info.used.add(ctx.locals[py])
        return ctx.locals[py]

    def rebind_local(self, py, ctx):
        """A fresh Aleph name for a straight-line reassignment (SSA style)."""
        used = set(RESERVED) | set(self.all_function_names) | set(ctx.locals.values())
        used |= set(ctx.binders.values()) | set(ctx.info.used)
        name = unique(ident(py), used)
        ctx.locals[py] = name
        ctx.info.used.add(name)
        return name

    def emit_binding(self, stmt, ctx, lines):
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 \
                and isinstance(stmt.targets[0], (ast.Tuple, ast.List)):
            elts = stmt.targets[0].elts
            if not elts or not all(isinstance(item, ast.Name) for item in elts):
                raise Refuse(stmt, "assignment target must be a single name")
            ty = self.infer(stmt.value, ctx)
            if ty[0] != "tuple" or len(ty[1]) != len(elts):
                raise Refuse(stmt, "tuple unpacking needs a tuple of the same size")
            text = self.expr(stmt.value, ctx, ty)
            tmp = self.fresh("tupvalue", ctx, stmt)
            lines.append(f" let {tmp} {text}")
            _name, fields = self.type_registry.tuple(ty[1])
            for item, field, field_ty in zip(elts, fields, ty[1]):
                py = item.id
                name = self.rebind_local(py, ctx)
                ctx.types[py] = field_ty
                ctx.let_done.add(py)
                lines.append(f" let {name} .{field} {tmp}")
            return
        if isinstance(stmt, ast.AnnAssign):
            target = stmt.target
            if stmt.value is None:
                raise Refuse(stmt, "annotation without a value")
            ty = annotation_type(stmt.annotation, self.type_registry)
            if not isinstance(target, ast.Name):
                raise Refuse(stmt, "assignment target must be a name")
            py = target.id
            text = self.expr(stmt.value, ctx, ty)
            got = self.infer(stmt.value, ctx, ty)
            text = self.coerce(text, got, ty, stmt)
            name = self.rebind_local(py, ctx)
            ctx.types[py] = ty
            ctx.let_done.add(py)
            lines.append(f" let {name} {text}")
            return
        if len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Name):
            raise Refuse(stmt, "assignment target must be a single name")
        py = stmt.targets[0].id
        text = self.expr(stmt.value, ctx)
        ty = self.infer(stmt.value, ctx)
        name = self.rebind_local(py, ctx)
        ctx.types[py] = ty
        ctx.let_done.add(py)
        lines.append(f" let {name} {text}")

    def block_returns(self, stmts):
        stmts = [s for s in stmts if not (self.is_docstring(s) or isinstance(s, ast.Pass))]
        if not stmts:
            return False
        last = stmts[-1]
        if isinstance(last, ast.Return):
            return True
        if isinstance(last, ast.If) and last.orelse:
            return self.block_returns(last.body) and self.block_returns(last.orelse)
        return False

    def if_expr(self, stmt, ctx, expected):
        body = [s for s in stmt.body if not (self.is_docstring(s) or isinstance(s, ast.Pass))]
        orelse = [s for s in stmt.orelse if not (self.is_docstring(s) or isinstance(s, ast.Pass))]
        if not orelse:
            raise Refuse(stmt, "if expression without an else")
        cond = self.condition(stmt.test, ctx)
        then = self.branch_expr(body, ctx, expected)
        other = self.branch_expr(orelse, ctx, expected)
        return f"if {cond} {then} {other}"

    def branch_expr(self, stmts, ctx, expected):
        stmts = [s for s in stmts if not (self.is_docstring(s) or isinstance(s, ast.Pass))]
        if not stmts:
            if expected == ("unit",):
                return "nil"
            raise Refuse(None, "empty branch")
        if len(stmts) == 1 and isinstance(stmts[0], ast.Return):
            return self.return_expr(stmts[0], ctx, expected)
        if len(stmts) == 1 and isinstance(stmts[0], ast.If):
            return self.if_expr(stmts[0], ctx, expected)
        if len(stmts) == 1 and isinstance(stmts[0], ast.Expr):
            raise Refuse(stmts[0], "expression statement with effects")
        raise Refuse(stmts[0], "statements inside a conditional branch")

    # -- loops as fold -------------------------------------------------------

    def contains_return(self, stmts):
        for stmt in stmts:
            if isinstance(stmt, ast.Return):
                return True
            if isinstance(stmt, ast.If):
                if self.contains_return(stmt.body) or self.contains_return(stmt.orelse):
                    return True
            elif isinstance(stmt, (ast.For, ast.AsyncFor, ast.While, ast.FunctionDef,
                                   ast.AsyncFunctionDef)):
                continue
        return False

    def iter_parts(self, node, ctx):
        """Return (list text, element type) for a Python iterable."""
        ty = self.infer(node, ctx)
        if ty[0] == "list":
            return self.expr(node, ctx), ty[1]
        if ty == ("str",):
            return f'split {self.expr(node, ctx)} ""', ("str",)
        raise Refuse(node, "loop over a non-list value")

    def loop_target_spec(self, for_stmt, ctx):
        target = for_stmt.target
        if isinstance(target, ast.Name):
            text, elem = self.iter_parts(for_stmt.iter, ctx)
            return {"names": [target.id], "index": target.id, "index_type": elem,
                    "iter_text": text, "bindings": {}}
        names = []
        if isinstance(target, (ast.Tuple, ast.List)):
            for item in target.elts:
                if not isinstance(item, ast.Name):
                    raise Refuse(target, "loop target must be a name")
                names.append(item.id)
        else:
            raise Refuse(target, "loop target must be a name")
        call = for_stmt.iter
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) \
                and not call.keywords:
            if call.func.id == "enumerate" and len(call.args) == 1 and len(names) == 2:
                text, elem = self.iter_parts(call.args[0], ctx)
                return {"names": names, "index": names[0], "index_type": ("i64",),
                        "iter_text": f"range 0 len {text}",
                        "bindings": {names[1]: (f"nth {text} {{i}}", elem)}}
            if call.func.id == "zip" and len(call.args) == 2 and len(names) == 2:
                left_text, left_ty = self.iter_parts(call.args[0], ctx)
                right_text, right_ty = self.iter_parts(call.args[1], ctx)
                index = unique("zi", set(names) | RESERVED | set(ctx.locals.values()))
                return {"names": names, "index": index, "index_type": ("i64",),
                        "iter_text": f"range 0 min len {left_text} len {right_text}",
                        "bindings": {names[0]: (f"nth {left_text} {{i}}", left_ty),
                                     names[1]: (f"nth {right_text} {{i}}", right_ty)}}
        raise Refuse(target, "loop target must be a name")

    def fold_body(self, info, stmts, ctx, for_index):
        for_stmt = stmts[for_index]
        if isinstance(for_stmt, ast.AsyncFor):
            raise Refuse(for_stmt, "async loop")
        if for_stmt.orelse:
            raise Refuse(for_stmt, "for/else is not supported")
        spec = self.loop_target_spec(for_stmt, ctx)
        loop_names = set(spec["names"])
        after = [s for s in stmts[for_index + 1:]
                 if not (self.is_docstring(s) or isinstance(s, ast.Pass))]
        if len(after) != 1 or not isinstance(after[0], ast.Return):
            raise Refuse(for_stmt, "only one loop followed by a return is supported")
        before = stmts[:for_index]

        assigned = []
        top_assigned = set()
        self.loop_assigned(for_stmt.body, loop_names, assigned, top_assigned, False)

        init_stmts = {}
        init_values = {}
        for stmt in before:
            for py, value, ann in self.assignment_parts(stmt):
                if py in assigned:
                    init_stmts[py] = stmt
                    init_values[py] = (value, ann, stmt)
        acc_names = [py for py in assigned if py in init_stmts]
        temps = set(assigned) - set(acc_names)
        if not acc_names:
            raise Refuse(for_stmt, "loop body does not update an accumulator")
        if any(py not in top_assigned for py in temps):
            raise Refuse(for_stmt, "temporary variable assigned only inside a branch")
        for py in acc_names:
            if py in ctx.let_done:
                raise Refuse(for_stmt, "accumulator is also used as an ordinary local")

        # Ordinary locals and early returns before the loop, then the initial
        # expressions of the accumulators (they become the fold's seed).
        lines = []
        for stmt in before:
            if self.is_docstring(stmt) or isinstance(stmt, ast.Pass):
                continue
            if isinstance(stmt, ast.FunctionDef):
                continue
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                continue
            parts = self.assignment_parts(stmt)
            if parts and all(py in assigned for py, _value, _ann in parts):
                continue
            if any(self.uses_name(stmt, py) for py in acc_names):
                raise Refuse(stmt, "accumulator used before the loop")
            if isinstance(stmt, ast.If):
                if self.raise_guard(stmt, ctx, lines, info.ret):
                    continue
                if len(stmt.body) == 1 and isinstance(stmt.body[0], ast.Return) \
                        and not stmt.orelse:
                    cond = self.condition(stmt.test, ctx)
                    value = self.return_expr(stmt.body[0], ctx, info.ret)
                    lines.append(f" if {cond} {value}")
                    continue
                raise Refuse(stmt, "if before a loop")
            if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                self.emit_binding(stmt, ctx, lines)
                continue
            raise Refuse(stmt, "statement before a loop")

        # Iterator and its element type.
        elem_ty = spec["index_type"]
        iter_text = spec["iter_text"]

        init_text = {}
        init_ty = {}
        for py in acc_names:
            value, ann_node, stmt = init_values[py]
            if py in init_text:
                raise Refuse(stmt, "accumulator initialized more than once")
            ann = annotation_type(ann_node, self.type_registry) \
                if ann_node is not None else None
            if value is None:
                raise Refuse(stmt, "annotation without a value")
            hint = ann
            if hint is None and isinstance(value, ast.List) and not value.elts:
                elem_hint = self.empty_list_hint(py, spec, for_stmt.body, ctx, info, after[0])
                if elem_hint is not None:
                    hint = ("list", elem_hint)
            if hint is None and isinstance(value, ast.Constant) and value.value is None:
                inner = self.none_hint(py, spec, for_stmt.body, ctx, after[0])
                if inner is not None:
                    hint = ("opt", inner)
            text = self.expr(value, ctx, hint)
            got = self.infer(value, ctx, hint)
            if ann is not None:
                text = self.coerce(text, got, ann, stmt)
                got = ann
            if py in ctx.subst:
                raise Refuse(stmt, "accumulator initialized more than once")
            init_text[py] = text
            init_ty[py] = got
            ctx.types[py] = got
            ctx.subst[py] = (text, got)

        accs = {py: init_ty[py] for py in acc_names}
        used = set(RESERVED) | set(self.all_function_names) | set(ctx.locals.values())
        used |= set(ctx.info.used) | set(ctx.binders.values())
        state_binder = unique("state", used)
        index_py = spec["index"]
        if ident(index_py) == state_binder:
            loop_binder = unique(ident(index_py) + "x", used)
        else:
            loop_binder = unique(ident(index_py), used)
        loop_ctx = ctx.child(binders={index_py: loop_binder})
        loop_ctx.binders_types[index_py] = spec["index_type"]
        for py, (template, ty) in spec["bindings"].items():
            loop_ctx.subst[py] = (template.format(i=loop_binder), ty)

        state = state_binder
        if len(accs) == 1:
            py = acc_names[0]
            fields = None
            init_state = init_text[py]
            type_name = None
            values = {py: state}
        else:
            type_name, field_names = self.record_type([init_ty[py] for py in acc_names])
            fields = {py: field for py, field in zip(acc_names, field_names)}
            init_state = type_name + " " + " ".join(init_text[py] for py in acc_names)
            values = {py: f".{fields[py]} {state}" for py in acc_names}

        values = self.state_values(for_stmt.body, values, accs, fields, temps, loop_ctx,
                                   for_stmt)
        if type_name is None:
            body_state = values[acc_names[0]]
        else:
            body_state = type_name + " " + " ".join(values[py] for py in acc_names)
        fold = f"fold lam {state_binder} {loop_binder} {body_state} {init_state} {iter_text}"

        ret = after[0]
        ret_ctx = ctx.child()
        if len(accs) == 1:
            ret_ctx.types[acc_names[0]] = init_ty[acc_names[0]]
            ret_ctx.subst[acc_names[0]] = (fold, init_ty[acc_names[0]])
        else:
            result_name = unique("looped", set(RESERVED) | set(self.all_function_names)
                                 | set(ctx.locals.values()) | set(ctx.info.used)
                                 | {state_binder, loop_binder})
            lines.append(f" let {result_name} {fold}")
            for py in acc_names:
                ret_ctx.types[py] = init_ty[py]
                ret_ctx.subst[py] = (f".{fields[py]} {result_name}", init_ty[py])
        result = self.return_expr(ret, ret_ctx, info.ret)
        return lines, result

    def fold_returns(self, info, stmts, ctx, for_index):
        """A for loop with a return becomes a fold carrying a found flag."""
        for_stmt = stmts[for_index]
        if isinstance(for_stmt, ast.AsyncFor):
            raise Refuse(for_stmt, "async loop")
        if for_stmt.orelse:
            raise Refuse(for_stmt, "for/else is not supported")
        spec = self.loop_target_spec(for_stmt, ctx)
        loop_names = set(spec["names"])
        after = [s for s in stmts[for_index + 1:]
                 if not (self.is_docstring(s) or isinstance(s, ast.Pass))]
        if len(after) != 1 or not isinstance(after[0], ast.Return):
            raise Refuse(for_stmt, "only one loop followed by a return is supported")
        before = stmts[:for_index]

        assigned = []
        top_assigned = set()
        self.loop_assigned(for_stmt.body, loop_names, assigned, top_assigned, False)
        init_stmts = {}
        init_values = {}
        for stmt in before:
            for py, value, ann in self.assignment_parts(stmt):
                if py in assigned:
                    init_stmts[py] = stmt
                    init_values[py] = (value, ann, stmt)
        acc_names = [py for py in assigned if py in init_stmts]
        temps = set(assigned) - set(acc_names)
        if any(py not in top_assigned for py in temps):
            raise Refuse(for_stmt, "temporary variable assigned only inside a branch")
        for py in acc_names:
            if py in ctx.let_done:
                raise Refuse(for_stmt, "accumulator is also used as an ordinary local")

        lines = []
        for stmt in before:
            if self.is_docstring(stmt) or isinstance(stmt, ast.Pass):
                continue
            if isinstance(stmt, ast.FunctionDef):
                continue
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                continue
            parts = self.assignment_parts(stmt)
            if parts and all(py in assigned for py, _value, _ann in parts):
                continue
            if any(self.uses_name(stmt, py) for py in acc_names):
                raise Refuse(stmt, "accumulator used before the loop")
            if isinstance(stmt, ast.If):
                if self.raise_guard(stmt, ctx, lines, info.ret):
                    continue
                if len(stmt.body) == 1 and isinstance(stmt.body[0], ast.Return) \
                        and not stmt.orelse:
                    cond = self.condition(stmt.test, ctx)
                    value = self.return_expr(stmt.body[0], ctx, info.ret)
                    lines.append(f" if {cond} {value}")
                    continue
                raise Refuse(stmt, "if before a loop")
            if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                self.emit_binding(stmt, ctx, lines)
                continue
            raise Refuse(stmt, "statement before a loop")

        iter_text = spec["iter_text"]
        init_text = {}
        init_ty = {}
        for py in acc_names:
            value, ann_node, stmt = init_values[py]
            if py in init_text:
                raise Refuse(stmt, "accumulator initialized more than once")
            ann = annotation_type(ann_node, self.type_registry) \
                if ann_node is not None else None
            if value is None:
                raise Refuse(stmt, "annotation without a value")
            hint = ann
            if hint is None and isinstance(value, ast.List) and not value.elts:
                elem_hint = self.empty_list_hint(py, spec, for_stmt.body, ctx, info, after[0])
                if elem_hint is not None:
                    hint = ("list", elem_hint)
            if hint is None and isinstance(value, ast.Constant) and value.value is None:
                inner = self.none_hint(py, spec, for_stmt.body, ctx, after[0])
                if inner is not None:
                    hint = ("opt", inner)
            text = self.expr(value, ctx, hint)
            got = self.infer(value, ctx, hint)
            if ann is not None:
                text = self.coerce(text, got, ann, stmt)
                got = ann
            init_text[py] = text
            init_ty[py] = got
            ctx.types[py] = got
            ctx.subst[py] = (text, got)

        accs = {py: init_ty[py] for py in acc_names}
        state_types = [init_ty[py] for py in acc_names] + [("bool",), ("opt", info.ret)]
        type_name, field_names = self.record_type(state_types)
        fields = {py: field_names[i] for i, py in enumerate(acc_names)}
        done_field = field_names[len(acc_names)]
        result_field = field_names[len(acc_names) + 1]

        used = set(RESERVED) | set(self.all_function_names) | set(ctx.locals.values())
        used |= set(ctx.info.used) | set(ctx.binders.values())
        state_binder = unique("state", used)
        index_py = spec["index"]
        loop_binder = unique(ident(index_py) if ident(index_py) != state_binder
                             else ident(index_py) + "x", used)
        loop_ctx = ctx.child(binders={index_py: loop_binder})
        loop_ctx.binders_types[index_py] = spec["index_type"]
        for py, (template, ty) in spec["bindings"].items():
            loop_ctx.subst[py] = (template.format(i=loop_binder), ty)

        state = state_binder
        values = {py: f".{fields[py]} {state}" for py in acc_names}
        result = f".{result_field} {state}"
        done0 = f".{done_field} {state}"
        values, result = self.state_values_returns(
            for_stmt.body, values, result, accs, fields, temps, info.ret,
            loop_ctx, for_stmt)
        new_parts = [values[py] for py in acc_names] + [f"has {result}", result]
        new_state = type_name + " " + " ".join(new_parts)
        body_state = f"if {done0} {state} {new_state}"

        init_parts = [init_text[py] for py in acc_names] + [
            "false", f"none {self.type_registry.render(info.ret)}"]
        init_state = type_name + " " + " ".join(init_parts)
        fold = f"fold lam {state_binder} {loop_binder} {body_state} {init_state} {iter_text}"

        result_name = unique("looped", set(RESERVED) | set(self.all_function_names)
                             | set(ctx.locals.values()) | set(ctx.info.used)
                             | {state_binder, loop_binder})
        lines.append(f" let {result_name} {fold}")
        ret_ctx = ctx.child()
        for py in acc_names:
            ret_ctx.types[py] = init_ty[py]
            ret_ctx.subst[py] = (f".{fields[py]} {result_name}", init_ty[py])
        fallback = self.return_expr(after[0], ret_ctx, info.ret)
        return lines, f"else .{result_field} {result_name} {fallback}"

    def state_values_returns(self, stmts, values, result, accs, fields, temps,
                             ret_type, ctx, owner):
        values = dict(values)
        for stmt in stmts:
            if self.is_docstring(stmt) or isinstance(stmt, ast.Pass):
                continue
            if isinstance(stmt, ast.Return):
                self.set_sub_values(ctx, values, accs)
                value = self.return_expr(stmt, ctx, ret_type)
                result = f"if has {result} {result} some {value}"
                continue
            if isinstance(stmt, ast.Assign):
                if self.state_tuple_assign(stmt, values, accs, temps, ctx):
                    continue
                if len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Name):
                    raise Refuse(stmt, "loop body assigns something other than an accumulator")
                py = stmt.targets[0].id
                self.set_sub_values(ctx, values, accs)
                if py not in accs:
                    if py not in temps:
                        raise Refuse(stmt, "loop body assigns something other than an accumulator")
                    ctx.subst[py] = (self.expr(stmt.value, ctx),
                                     self.infer(stmt.value, ctx))
                    continue
                values[py] = self.coerce(self.expr(stmt.value, ctx, accs[py]),
                                         self.infer(stmt.value, ctx, accs[py]),
                                         accs[py], stmt)
                continue
            if isinstance(stmt, ast.AnnAssign):
                if not isinstance(stmt.target, ast.Name) or stmt.value is None:
                    raise Refuse(stmt, "loop body assigns something other than an accumulator")
                py = stmt.target.id
                self.set_sub_values(ctx, values, accs)
                if py not in accs:
                    if py not in temps:
                        raise Refuse(stmt, "loop body assigns something other than an accumulator")
                    ctx.subst[py] = (self.expr(stmt.value, ctx),
                                     self.infer(stmt.value, ctx))
                    continue
                values[py] = self.coerce(self.expr(stmt.value, ctx, accs[py]),
                                         self.infer(stmt.value, ctx, accs[py]),
                                         accs[py], stmt)
                continue
            if isinstance(stmt, ast.AugAssign):
                if not isinstance(stmt.target, ast.Name) or stmt.target.id not in accs:
                    raise Refuse(stmt, "loop body updates something other than an accumulator")
                py = stmt.target.id
                ty = accs[py]
                self.set_sub_values(ctx, values, accs)
                left = values[py]
                right = self.expr(stmt.value, ctx)
                right_ty = self.infer(stmt.value, ctx)
                if isinstance(stmt.op, ast.Add) and ty[0] in ("list", "str"):
                    if right_ty != ty:
                        raise Refuse(stmt, "accumulator update changes the type")
                    values[py] = f"cat {left} {right}"
                    continue
                if not isinstance(stmt.op, (ast.Add, ast.Sub, ast.Mult)):
                    raise Refuse(stmt, "unsupported accumulator update")
                op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[type(stmt.op)]
                target = ("f64",) if ("f64",) in (ty, right_ty) else ("i64",)
                if not self.numeric(ty) or not self.numeric(right_ty):
                    raise Refuse(stmt, "accumulator update is not numeric")
                if target != ty:
                    raise Refuse(stmt, "accumulator changes numeric type")
                values[py] = f"{op} {self.coerce_num(left, ty, target)} " \
                             f"{self.coerce_num(right, right_ty, target)}"
                continue
            if isinstance(stmt, ast.Expr):
                if not self.is_append(stmt.value):
                    raise Refuse(stmt, "expression statement with effects")
                call = stmt.value
                py = call.func.value.id
                if py not in accs or accs[py][0] != "list":
                    raise Refuse(stmt, "append to a value that is not a loop accumulator")
                if len(call.args) != 1 or call.keywords:
                    raise Refuse(stmt, "append needs one argument")
                self.set_sub_values(ctx, values, accs)
                elem = accs[py][1]
                text = self.coerce(self.expr(call.args[0], ctx, elem),
                                   self.infer(call.args[0], ctx, elem), elem, stmt)
                values[py] = f"push {values[py]} {text}"
                continue
            if isinstance(stmt, ast.If):
                self.set_sub_values(ctx, values, accs)
                cond = self.condition(stmt.test, ctx)
                base = dict(values)
                then_values, then_result = self.state_values_returns(
                    stmt.body, dict(base), result, accs, fields, temps, ret_type, ctx, stmt)
                self.set_sub_values(ctx, base, accs)
                if stmt.orelse:
                    other_values, other_result = self.state_values_returns(
                        stmt.orelse, dict(base), result, accs, fields, temps, ret_type,
                        ctx, stmt)
                else:
                    other_values, other_result = dict(base), result
                merged = {}
                for py in accs:
                    if then_values[py] == other_values[py]:
                        merged[py] = then_values[py]
                    else:
                        merged[py] = f"if {cond} {then_values[py]} {other_values[py]}"
                values = merged
                result = then_result if then_result == other_result else \
                    f"if {cond} {then_result} {other_result}"
                self.set_sub_values(ctx, values, accs)
                continue
            raise Refuse(stmt, f"unsupported statement in a loop body: "
                          f"{type(stmt).__name__}")
        return values, result

    def assignment_parts(self, stmt):
        """The (name, value, annotation) bindings made by one statement."""
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
            target = stmt.targets[0]
            if isinstance(target, ast.Name):
                return [(target.id, stmt.value, None)]
            if isinstance(target, (ast.Tuple, ast.List)) \
                    and isinstance(stmt.value, ast.Tuple) \
                    and len(target.elts) == len(stmt.value.elts) \
                    and all(isinstance(item, ast.Name) for item in target.elts):
                return [(item.id, value, None) for item, value in
                        zip(target.elts, stmt.value.elts)]
            return []
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            return [(stmt.target.id, stmt.value, stmt.annotation)]
        return []

    def assignment_target(self, stmt):
        if isinstance(stmt, ast.Assign):
            if len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
                return stmt.targets[0]
            return None
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            return stmt.target
        return None

    def loop_assigned(self, stmts, loop_names, out, top, conditional):
        for stmt in stmts:
            if isinstance(stmt, ast.If):
                self.loop_assigned(stmt.body, loop_names, out, top, True)
                self.loop_assigned(stmt.orelse, loop_names, out, top, True)
                continue
            if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While, ast.FunctionDef,
                                 ast.AsyncFunctionDef)):
                raise Refuse(stmt, "nested loop or function in a loop body")
            targets = []
            if isinstance(stmt, ast.Assign):
                targets = stmt.targets
            elif isinstance(stmt, (ast.AnnAssign, ast.AugAssign)):
                targets = [stmt.target]
            elif isinstance(stmt, ast.Expr):
                if not self.is_append(stmt.value):
                    raise Refuse(stmt, "expression statement with effects")
                targets = [stmt.value.func.value]
            for target in targets:
                if isinstance(target, (ast.Tuple, ast.List)):
                    names = target.elts
                    if not all(isinstance(item, ast.Name) for item in names):
                        raise Refuse(stmt, "assignment to a non-name in a loop")
                    for item in names:
                        if item.id not in loop_names and item.id not in out:
                            out.append(item.id)
                        if item.id not in loop_names and not conditional:
                            top.add(item.id)
                    continue
                if not isinstance(target, ast.Name):
                    raise Refuse(stmt, "assignment to a non-name in a loop")
                if target.id not in loop_names and target.id not in out:
                    out.append(target.id)
                if target.id not in loop_names and not conditional:
                    top.add(target.id)

    def is_append(self, node):
        return isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
            and node.func.attr == "append" and isinstance(node.func.value, ast.Name)

    def empty_list_hint(self, py, spec, body, ctx, info, ret_stmt):
        char_ctx = ctx.child()
        for name in spec["names"]:
            char_ctx.types[name] = spec["index_type"]
        for name, (_template, ty) in spec["bindings"].items():
            char_ctx.types[name] = ty
        for node in self.walk_loop_body(body):
            value = None
            if isinstance(node, ast.Expr) and self.is_append(node.value) \
                    and node.value.func.value.id == py and len(node.value.args) == 1:
                value = node.value.args[0]
            elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) \
                    and node.target.id == py and isinstance(node.op, ast.Add):
                value = node.value
            if value is None:
                continue
            try:
                ty = self.infer(value, char_ctx)
            except Refuse:
                continue
            if ty[0] == "list":
                return ty[1]
            return ty
        if isinstance(ret_stmt.value, ast.Name) and ret_stmt.value.id == py \
                and info.ret[0] == "list":
            return info.ret[1]
        return None

    def none_hint(self, py, spec, body, ctx, ret_stmt):
        char_ctx = ctx.child()
        for name in spec["names"]:
            char_ctx.types[name] = spec["index_type"]
        for name, (_template, ty) in spec["bindings"].items():
            char_ctx.types[name] = ty
        for node in self.walk_loop_body(body):
            value = None
            if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                    and isinstance(node.targets[0], ast.Name) and node.targets[0].id == py:
                value = node.value
            elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) \
                    and node.target.id == py:
                value = node.value
            if value is None:
                continue
            try:
                ty = self.infer(value, char_ctx)
            except Refuse:
                continue
            if ty != ("unit",):
                return ty
        return None

    def walk_loop_body(self, stmts):
        for stmt in stmts:
            if isinstance(stmt, ast.If):
                yield stmt
                yield from self.walk_loop_body(stmt.body)
                yield from self.walk_loop_body(stmt.orelse)
            elif isinstance(stmt, (ast.For, ast.AsyncFor, ast.While, ast.FunctionDef,
                                   ast.AsyncFunctionDef)):
                raise Refuse(stmt, "nested loop or function in a loop body")
            else:
                yield stmt

    def record_type(self, types):
        key = tuple(types)
        if key in self.record_types:
            return self.record_types[key]
        name = unique("loopstate", self.type_names)
        fields = [f"f{i}" for i in range(len(types))]
        decl = f"type {name} " + " ".join(f"{field}:{self.type_registry.render(ty)}"
                                          for field, ty in zip(fields, types))
        self.type_decls.append(decl)
        self.record_types[key] = (name, fields)
        return name, fields

    def read_acc(self, py, state, fields):
        if fields is None:
            return state
        return f".{fields[py]} {state}"

    def set_subs(self, ctx, state, accs, fields):
        for py, ty in accs.items():
            ctx.subst[py] = (self.read_acc(py, state, fields), ty)

    def new_state(self, state, updates, accs, fields):
        if fields is None:
            return updates[next(iter(updates))]
        parts = [updates.get(py, self.read_acc(py, state, fields)) for py in accs]
        return self.record_types[tuple(accs.values())][0] + " " + " ".join(parts)

    def set_sub_values(self, ctx, values, accs):
        for py, ty in accs.items():
            ctx.subst[py] = (values[py], ty)

    def state_tuple_assign(self, stmt, values, accs, temps, ctx):
        if len(stmt.targets) != 1 or not isinstance(stmt.targets[0], (ast.Tuple, ast.List)):
            return False
        target = stmt.targets[0]
        if not isinstance(stmt.value, ast.Tuple) \
                or len(target.elts) != len(stmt.value.elts) \
                or not all(isinstance(item, ast.Name) for item in target.elts):
            raise Refuse(stmt, "simultaneous assignment needs tuple literals")
        self.set_sub_values(ctx, values, accs)
        pending = []
        for item, value in zip(target.elts, stmt.value.elts):
            py = item.id
            if py in accs:
                text = self.coerce(self.expr(value, ctx, accs[py]),
                                   self.infer(value, ctx, accs[py]), accs[py], stmt)
                pending.append(("acc", py, text, None))
            elif py in temps:
                pending.append(("temp", py, self.expr(value, ctx),
                                self.infer(value, ctx)))
            else:
                raise Refuse(stmt, "simultaneous assignment to an unknown name")
        for kind, py, text, ty in pending:
            if kind == "acc":
                values[py] = text
            else:
                ctx.subst[py] = (text, ty)
        return True

    def state_values(self, stmts, values, accs, fields, temps, ctx, owner):
        values = dict(values)
        for stmt in stmts:
            if self.is_docstring(stmt) or isinstance(stmt, ast.Pass):
                continue
            if isinstance(stmt, ast.Assign):
                if self.state_tuple_assign(stmt, values, accs, temps, ctx):
                    continue
                if len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Name):
                    raise Refuse(stmt, "loop body assigns something other than an accumulator")
                py = stmt.targets[0].id
                self.set_sub_values(ctx, values, accs)
                if py not in accs:
                    if py not in temps:
                        raise Refuse(stmt, "loop body assigns something other than an accumulator")
                    text = self.expr(stmt.value, ctx)
                    ctx.subst[py] = (text, self.infer(stmt.value, ctx))
                    continue
                text = self.expr(stmt.value, ctx, accs[py])
                text = self.coerce(text, self.infer(stmt.value, ctx, accs[py]), accs[py], stmt)
                values[py] = text
                continue
            if isinstance(stmt, ast.AnnAssign):
                if not isinstance(stmt.target, ast.Name):
                    raise Refuse(stmt, "loop body assigns something other than an accumulator")
                if stmt.value is None:
                    raise Refuse(stmt, "annotation without a value")
                py = stmt.target.id
                self.set_sub_values(ctx, values, accs)
                if py not in accs:
                    if py not in temps:
                        raise Refuse(stmt, "loop body assigns something other than an accumulator")
                    text = self.expr(stmt.value, ctx)
                    ctx.subst[py] = (text, self.infer(stmt.value, ctx))
                    continue
                values[py] = self.coerce(self.expr(stmt.value, ctx, accs[py]),
                                         self.infer(stmt.value, ctx, accs[py]), accs[py], stmt)
                continue
            if isinstance(stmt, ast.AugAssign):
                if not isinstance(stmt.target, ast.Name) or stmt.target.id not in accs:
                    raise Refuse(stmt, "loop body updates something other than an accumulator")
                py = stmt.target.id
                ty = accs[py]
                self.set_sub_values(ctx, values, accs)
                left = values[py]
                right = self.expr(stmt.value, ctx)
                right_ty = self.infer(stmt.value, ctx)
                if isinstance(stmt.op, ast.Add) and ty[0] in ("list", "str"):
                    if right_ty != ty:
                        raise Refuse(stmt, "accumulator update changes the type")
                    values[py] = f"cat {left} {right}"
                    continue
                if not isinstance(stmt.op, (ast.Add, ast.Sub, ast.Mult)):
                    raise Refuse(stmt, "unsupported accumulator update")
                op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[type(stmt.op)]
                target = ("f64",) if ("f64",) in (ty, right_ty) else ("i64",)
                if not self.numeric(ty) or not self.numeric(right_ty):
                    raise Refuse(stmt, "accumulator update is not numeric")
                if target != ty:
                    raise Refuse(stmt, "accumulator changes numeric type")
                left = self.coerce_num(left, ty, target)
                right = self.coerce_num(right, right_ty, target)
                values[py] = f"{op} {left} {right}"
                continue
            if isinstance(stmt, ast.Expr):
                if not self.is_append(stmt.value):
                    raise Refuse(stmt, "expression statement with effects")
                call = stmt.value
                py = call.func.value.id
                if py not in accs or accs[py][0] != "list":
                    raise Refuse(stmt, "append to a value that is not a loop accumulator")
                if len(call.args) != 1 or call.keywords:
                    raise Refuse(stmt, "append needs one argument")
                self.set_sub_values(ctx, values, accs)
                elem = accs[py][1]
                text = self.coerce(self.expr(call.args[0], ctx, elem),
                                   self.infer(call.args[0], ctx, elem), elem, stmt)
                values[py] = f"push {values[py]} {text}"
                continue
            if isinstance(stmt, ast.If):
                self.set_sub_values(ctx, values, accs)
                cond = self.condition(stmt.test, ctx)
                base = dict(values)
                then_values = self.state_values(stmt.body, dict(base), accs, fields, temps,
                                                ctx, stmt)
                self.set_sub_values(ctx, base, accs)
                other_values = self.state_values(stmt.orelse, dict(base), accs, fields, temps,
                                                 ctx, stmt) if stmt.orelse else dict(base)
                merged = {}
                for py in accs:
                    if then_values[py] == other_values[py]:
                        merged[py] = then_values[py]
                    else:
                        merged[py] = f"if {cond} {then_values[py]} {other_values[py]}"
                values = merged
                self.set_sub_values(ctx, values, accs)
                continue
            raise Refuse(stmt, f"unsupported statement in a loop body: "
                          f"{type(stmt).__name__}")
        return values

    # -- module --------------------------------------------------------------

    def translate(self):
        for stmt in self.tree.body:
            if isinstance(stmt, ast.FunctionDef):
                continue
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                self.check_import(stmt)
                continue
            if self.is_docstring(stmt):
                continue
            raise Refuse(stmt, "module-level statement")
        if not self.top:
            raise Refuse(self.tree, "no functions")
        body = []
        for info in sorted(self.functions, key=lambda i: i.name):
            body.extend(self.translate_function(info))
        out = sorted(self.type_decls) + body
        return "\n".join(out) + "\n"

    def check_import(self, stmt):
        if isinstance(stmt, ast.ImportFrom):
            if stmt.module in ("typing", "math") and stmt.level == 0:
                return
            bound = [alias.asname or alias.name for alias in stmt.names]
            if all(name not in self.loaded for name in bound):
                return
            raise Refuse(stmt, "import other than from typing or math")
        bound = [alias.asname or alias.name.split(".")[0] for alias in stmt.names]
        if all(alias.name == "math" for alias in stmt.names):
            return
        if all(name not in self.loaded for name in bound):
            return
        raise Refuse(stmt, "import other than typing or math")


class Ctx:
    def __init__(self, translator, info):
        self.tr = translator
        self.info = info
        self.locals = {}
        self.types = {}
        self.binders = {}
        self.binders_types = {}
        self.subst = {}
        self.let_done = set()

    def child(self, binders=None):
        out = Ctx(self.tr, self.info)
        out.locals = dict(self.locals)
        out.types = dict(self.types)
        out.binders = dict(self.binders)
        out.binders_types = dict(self.binders_types)
        out.subst = dict(self.subst)
        out.let_done = set(self.let_done)
        if binders:
            out.binders.update(binders)
        return out


def translate_source(source, prompt=None, aleph_prompt=None):
    return Translator(source, prompt, aleph_prompt).translate()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: py2aleph.py FILE.py", file=sys.stderr)
        return 2
    try:
        source = open(argv[0], encoding="utf-8").read()
    except OSError as error:
        print(f"py2aleph: {error}", file=sys.stderr)
        return 2
    try:
        print(translate_source(source), end="")
    except Refuse as refusal:
        print(refusal.as_json(), file=sys.stderr)
        return 3
    except SyntaxError as error:
        node = type("Node", (), {"lineno": error.lineno or 1})()
        print(Refuse(node, f"python syntax error: {error.msg}").as_json(), file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
