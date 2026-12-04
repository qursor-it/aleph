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


def annotation_type(node):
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
            return ("list", annotation_type(items[0]))
        if base.id in ("Dict", "dict") and len(items) == 2:
            key = annotation_type(items[0])
            if key not in (("i64",), ("bool",), ("str",)):
                raise Refuse(node, "dict key type is not i64, bool or str")
            return ("dict", key, annotation_type(items[1]))
        if base.id == "Optional" and len(items) == 1:
            return ("opt", annotation_type(items[0]))
        raise Refuse(node, f"unsupported annotation {base.id}")
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        left = annotation_type(node.left)
        right = annotation_type(node.right)
        if left == ("unit",):
            return ("opt", right)
        if right == ("unit",):
            return ("opt", left)
        raise Refuse(node, "union annotation is not Optional")
    raise Refuse(node, "unsupported annotation")


def render_type(ty):
    if ty[0] == "list":
        return f"list {render_type(ty[1])}"
    if ty[0] == "opt":
        return f"opt {render_type(ty[1])}"
    if ty[0] == "dict":
        return f"dict {render_type(ty[1])} {render_type(ty[2])}"
    if len(ty) == 1:
        return ty[0]
    raise AssertionError(ty)


def default_value(ty):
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
    if ty[0] == "list":
        return f"empty {render_type(ty[1])}"
    if ty[0] == "opt":
        return f"none {render_type(ty[1])}"
    if ty[0] == "dict":
        return f"dict {render_type(ty[1])} {render_type(ty[2])}"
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


def value_expr(value, ty):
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
    if ty[0] == "list":
        if not isinstance(value, (list, tuple)):
            raise Refuse(None, "non-list value for list")
        if not value:
            return f"empty {render_type(ty[1])}"
        return "[" + " ".join(value_expr(v, ty[1]) for v in value) + "]"
    if ty[0] == "opt":
        if value is None:
            return f"none {render_type(ty[1])}"
        return "some " + value_expr(value, ty[1])
    if ty[0] == "dict":
        if not isinstance(value, dict):
            raise Refuse(None, "non-dict value for dict")
        out = f"dict {render_type(ty[1])} {render_type(ty[2])}"
        for key, item in value.items():
            out = f"put {out} {value_expr(key, ty[1])} {value_expr(item, ty[2])}"
        return out
    raise Refuse(None, f"cannot make a literal of type {render_type(ty)}")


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
    def __init__(self, source):
        self.tree = ast.parse(source)
        self.loaded = {n.id for n in ast.walk(self.tree)
                       if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        self.functions = []
        collect_functions(self.tree, None, self.functions)
        self.by_node = {id(info.node): info for info in self.functions}
        self.top = [info for info in self.functions if info.parent is None]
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
        # Resolve signatures before bodies.
        for info in self.functions:
            self.signature(info)
        self.check_captures()

    # -- names and signatures ------------------------------------------------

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
        info.ret = annotation_type(fn.returns)
        seen = set()
        for arg in args.args:
            if arg.annotation is None:
                raise Refuse(fn, f"parameter {arg.arg} without a type annotation")
            if arg.arg in seen:
                raise Refuse(fn, f"duplicate parameter {arg.arg}")
            seen.add(arg.arg)
            info.params.append((arg.arg, annotation_type(arg.annotation)))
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

    def fresh(self, base, ctx, node):
        used = set(RESERVED) | set(self.all_function_names) | set(ctx.locals.values())
        used |= set(ctx.binders.values())
        return unique(ident(base), used)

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
        return ty in (("bool",), ("i64",), ("f64",), ("str",)) or ty[0] == "list"

    def condition(self, node, ctx):
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return "not " + self.condition(node.operand, ctx)
        ty = self.infer(node, ctx)
        text = self.expr(node, ctx)
        if ty == ("bool",):
            return text
        if ty[0] == "list" or ty == ("str",):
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
                if value[0] != "list":
                    raise Refuse(node, "slicing a non-list value")
                return value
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
            raise Refuse(node, "attribute access is not supported")
        if isinstance(node, ast.Tuple):
            raise Refuse(node, "tuples are not supported")
        raise Refuse(node, f"unsupported expression {type(node).__name__}")

    def infer_compare(self, node, ctx):
        if len(node.ops) != len(node.comparators):
            raise Refuse(node, "malformed comparison")
        left = node.left
        left_ty = self.infer(left, ctx)
        for op, right in zip(node.ops, node.comparators):
            right_ty = self.infer(right, ctx)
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
                        or (right_ty[0] == "list" and left_ty == right_ty[1])):
                    raise Refuse(node, "membership test on an unsupported pair of types")
            else:
                if left_ty != right_ty:
                    raise Refuse(node, "comparison of different types")
                if isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)):
                    if not self.numeric(left_ty):
                        raise Refuse(node, "ordering comparison of non-numeric values")
                elif left_ty not in (("i64",), ("f64",), ("str",), ("bool",)):
                    raise Refuse(node, "comparison of non-primitive values")
            left, left_ty = right, right_ty

    def is_none(self, node):
        return isinstance(node, ast.Constant) and node.value is None

    def infer_comp(self, node, ctx, expected=None):
        elem_ty = self.comp_plan(node, ctx, expected)
        gen = node.generators[0]
        child = ctx.child(binders={gen.target.id: "x"})
        child.binders_types[gen.target.id] = elem_ty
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
        if not isinstance(gen.target, ast.Name):
            raise Refuse(node, "comprehension target must be a name")
        iter_ty = self.infer(gen.iter, ctx)
        if iter_ty[0] == "list":
            elem_ty = iter_ty[1]
        elif iter_ty == ("i64",):
            elem_ty = ("i64",)
        else:
            raise Refuse(node, "comprehension over a non-list value")
        return elem_ty

    def infer_call(self, node, ctx, expected=None):
        name = self.callee_name(node, ctx)
        if name == "len":
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
            if ty[0] not in ("list",) and ty != ("str",):
                raise Refuse(node, "len of a non-list, non-str value")
            return ("i64",)
        if name == "abs":
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
            if not self.numeric(ty):
                raise Refuse(node, "abs of a non-numeric value")
            return ty
        if name in ("min", "max"):
            if len(node.args) < 2 or node.keywords:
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
                if ty[0] != "list":
                    raise Refuse(node, "sorted of a non-list value")
                self.lambda_expr(keys[0].value, ctx, ty[1])
                return ty
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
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
            if ty == ("str",) and isinstance(node.args[0], ast.Constant):
                try:
                    int(node.args[0].value.strip())
                    return ("i64",)
                except ValueError:
                    pass
            raise Refuse(node, "int() is supported only on an int, bool or integer literal")
        if name == "float":
            self.arity(node, 1)
            ty = self.infer(node.args[0], ctx)
            if ty in (("f64",), ("i64",)):
                return ("f64",)
            if ty == ("str",) and isinstance(node.args[0], ast.Constant):
                try:
                    float(node.args[0].value.strip())
                    return ("f64",)
                except ValueError:
                    pass
            raise Refuse(node, "float() is supported only on a number or a float literal")
        if name == "range":
            if not 1 <= len(node.args) <= 3 or node.keywords:
                raise Refuse(node, "range needs one to three positional arguments")
            for arg in node.args:
                if self.infer(arg, ctx) != ("i64",):
                    raise Refuse(node, "range arguments must be integers")
            if len(node.args) == 3:
                step = node.args[2]
                if not (isinstance(step, ast.Constant) and step.value == 1):
                    raise Refuse(node, "range with a step other than 1")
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
            if self.infer(arg, ctx) != ("list", ("bool",)):
                raise Refuse(node, f"{name} over a non-list of booleans")
            return ("bool",)
        if name == "print":
            raise Refuse(node, "print is not supported")
        info = self.resolve_function(name, ctx.info)
        if info is not None:
            if len(node.args) != len(info.params) or node.keywords:
                raise Refuse(node, f"wrong number of arguments to {name}")
            return info.ret
        raise Refuse(node, f"unsupported call to {name}")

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
                    return f"none {render_type(expected[1])}"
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
                    return f"empty {render_type(expected[1])}"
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
            raise Refuse(node, "tuples are not supported")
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
            if not (isinstance(node.right, ast.Constant) and isinstance(node.right.value, int)
                    and not isinstance(node.right.value, bool) and node.right.value > 0):
                raise Refuse(node, "modulo is supported only with a positive constant divisor")
            rem = f"% {left} {right}"
            return f"if < {rem} 0 + {rem} {right} {rem}"
        target = ("f64",) if ("f64",) in (left_ty, right_ty) else ("i64",)
        if isinstance(node.op, ast.Div):
            if left_ty == ("i64",) and right_ty == ("i64",):
                raise Refuse(node, "integer true division has no exact Aleph equivalent")
            left = self.coerce_num(left, left_ty, ("f64",))
            right = self.coerce_num(right, right_ty, ("f64",))
            return f"/ {left} {right}"
        if isinstance(node.op, (ast.FloorDiv, ast.Mod, ast.Pow)):
            raise Refuse(node, f"{type(node.op).__name__} is not supported")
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
        left_ty = self.infer(left, ctx)
        for op, right in zip(node.ops, node.comparators):
            right_ty = self.infer(right, ctx)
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
                elif right_ty[0] == "list" and left_ty == right_ty[1]:
                    text = f"has index {self.expr(right, ctx)} {self.expr(left, ctx)}"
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

    def expr_call(self, node, ctx, expected=None):
        name = self.callee_name(node, ctx)
        if name == "len":
            self.arity(node, 1)
            return f"len {self.expr(node.args[0], ctx)}"
        if name == "abs":
            self.arity(node, 1)
            return f"abs {self.expr(node.args[0], ctx)}"
        if name in ("min", "max"):
            if len(node.args) < 2 or node.keywords:
                raise Refuse(node, f"{name} needs its positional arguments")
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
            return f"sum {self.expr(arg, ctx)}"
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
                if list_ty[0] != "list":
                    raise Refuse(node, "sorted of a non-list value")
                return f"sortby {self.lambda_expr(key, ctx, list_ty[1])} " \
                       f"{self.expr(node.args[0], ctx)}"
            self.arity(node, 1)
            return f"sort {self.expr(node.args[0], ctx)}"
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
            raise Refuse(node, "int() is supported only on an int, bool or integer literal")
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
            raise Refuse(node, "float() is supported only on a number or a float literal")
        if name == "range":
            if not 1 <= len(node.args) <= 3 or node.keywords:
                raise Refuse(node, "range needs one to three positional arguments")
            if len(node.args) == 1:
                return f"range 0 {self.expr(node.args[0], ctx, ('i64',))}"
            if len(node.args) == 2:
                return f"range {self.expr(node.args[0], ctx, ('i64',))} " \
                       f"{self.expr(node.args[1], ctx, ('i64',))}"
            step = node.args[2]
            if not (isinstance(step, ast.Constant) and step.value == 1):
                raise Refuse(node, "range with a step other than 1")
            return f"range {self.expr(node.args[0], ctx, ('i64',))} " \
                   f"{self.expr(node.args[1], ctx, ('i64',))}"
        if name == "list":
            self.arity(node, 1)
            return self.expr(node.args[0], ctx)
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
        iter_ty = self.infer(gen.iter, ctx)
        if iter_ty[0] != "list":
            raise Refuse(node, "comprehension over a non-list value")
        elem_ty = iter_ty[1]
        target = gen.target.id
        binder = self.fresh(target, ctx, node)
        child = ctx.child(binders={target: binder})
        child.binders_types[target] = elem_ty
        iter_text = self.expr(gen.iter, ctx)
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
                    and call_node.func.id == info.py_name and not call_node.keywords):
                continue
            if len(call_node.args) != len(info.params):
                continue
            try:
                args = [value_expr(literal_value(arg), ty)
                        for arg, (_py, ty) in zip(call_node.args, info.params)]
                want = value_expr(literal_value(want_node), info.ret)
            except Refuse:
                continue
            out.append(" ex " + " ".join([info.name] + args) + " = " + want)
        if not out:
            raise Refuse(info.node, "no examples")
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
            header += " " + " ".join(f"{info.locals[py]}:{render_type(ty)}"
                                     for py, ty in info.params)
        header += f" -> {render_type(info.ret)}"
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
        raise Refuse(node, f"type mismatch: expected {render_type(expected)}, "
                      f"found {render_type(got)}")

    def body_lines(self, info, stmts, ctx):
        # A single-accumulator for loop becomes fold; everything else is straight-line.
        for_index = next((i for i, s in enumerate(stmts)
                          if isinstance(s, (ast.For, ast.AsyncFor))), None)
        if for_index is not None:
            return self.fold_body(info, stmts, ctx, for_index)
        return self.straight_body(stmts, ctx, info.ret, info.node)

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

    def emit_binding(self, stmt, ctx, lines):
        if isinstance(stmt, ast.AnnAssign):
            target = stmt.target
            if stmt.value is None:
                raise Refuse(stmt, "annotation without a value")
            ty = annotation_type(stmt.annotation)
            if not isinstance(target, ast.Name):
                raise Refuse(stmt, "assignment target must be a name")
            py = target.id
            if py in ctx.let_done:
                raise Refuse(stmt, "reassigned local variable")
            text = self.expr(stmt.value, ctx, ty)
            got = self.infer(stmt.value, ctx, ty)
            text = self.coerce(text, got, ty, stmt)
            ctx.types[py] = ty
            ctx.let_done.add(py)
            lines.append(f" let {ctx.locals[py]} {text}")
            return
        if len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Name):
            raise Refuse(stmt, "assignment target must be a single name")
        py = stmt.targets[0].id
        if py in ctx.let_done:
            raise Refuse(stmt, "reassigned local variable")
        if ctx.info.assigned.get(py, 0) != 1:
            raise Refuse(stmt, "reassigned local variable")
        text = self.expr(stmt.value, ctx)
        ty = self.infer(stmt.value, ctx)
        ctx.types[py] = ty
        ctx.let_done.add(py)
        lines.append(f" let {ctx.locals[py]} {text}")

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

    def fold_body(self, info, stmts, ctx, for_index):
        for_stmt = stmts[for_index]
        if isinstance(for_stmt, ast.AsyncFor):
            raise Refuse(for_stmt, "async loop")
        if for_stmt.orelse:
            raise Refuse(for_stmt, "for/else is not supported")
        if not isinstance(for_stmt.target, ast.Name):
            raise Refuse(for_stmt, "loop target must be a name")
        loop_py = for_stmt.target.id
        after = [s for s in stmts[for_index + 1:] if not (self.is_docstring(s) or isinstance(s, ast.Pass))]
        if len(after) != 1 or not isinstance(after[0], ast.Return):
            raise Refuse(for_stmt, "only one loop followed by a return is supported")
        before = stmts[:for_index]

        # The loop may assign exactly one accumulator.
        assigned = []
        for node in self.loop_nodes(for_stmt.body):
            targets = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
                targets = [node.target]
            for target in targets:
                if not isinstance(target, ast.Name):
                    raise Refuse(node, "assignment to a non-name in a loop")
                if target.id != loop_py and target.id not in assigned:
                    assigned.append(target.id)
        if len(assigned) != 1:
            raise Refuse(for_stmt, "loop body must update exactly one accumulator")
        acc_py = assigned[0]

        # Init assignment before the loop, then ordinary lets.
        init_expr = None
        init_type = None
        lines = []
        for stmt in before:
            if self.is_docstring(stmt) or isinstance(stmt, ast.Pass):
                continue
            if isinstance(stmt, ast.FunctionDef):
                continue
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                continue
            if isinstance(stmt, ast.If):
                if len(stmt.body) == 1 and isinstance(stmt.body[0], ast.Return) \
                        and not stmt.orelse:
                    if self.uses_name(stmt.test, acc_py) or \
                            self.uses_name(stmt.body[0].value, acc_py):
                        raise Refuse(stmt, "accumulator used before the loop")
                    cond = self.condition(stmt.test, ctx)
                    value = self.return_expr(stmt.body[0], ctx, info.ret)
                    lines.append(f" if {cond} {value}")
                    continue
                raise Refuse(stmt, "if before a loop")
            if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                target = stmt.targets[0] if isinstance(stmt, ast.Assign) else stmt.target
                if not isinstance(target, ast.Name):
                    raise Refuse(stmt, "assignment target must be a name")
                if target.id == acc_py:
                    if init_expr is not None:
                        raise Refuse(stmt, "accumulator initialized more than once")
                    ann = annotation_type(stmt.annotation) if isinstance(stmt, ast.AnnAssign) else None
                    if isinstance(stmt, ast.AnnAssign) and stmt.value is None:
                        raise Refuse(stmt, "annotation without a value")
                    if self.uses_name(stmt.value, acc_py):
                        raise Refuse(stmt, "accumulator used before the loop")
                    init_expr = self.expr(stmt.value, ctx, ann)
                    init_type = self.infer(stmt.value, ctx, ann)
                    if ann is not None:
                        init_expr = self.coerce(init_expr, init_type, ann, stmt)
                        init_type = ann
                    continue
                if self.uses_name(stmt.value, acc_py):
                    raise Refuse(stmt, "accumulator used before the loop")
                self.emit_binding(stmt, ctx, lines)
                continue
            raise Refuse(stmt, "statement before a loop")
        if init_expr is None or acc_py not in info.assigned:
            raise Refuse(for_stmt, "accumulator is not initialized before the loop")
        if acc_py in ctx.let_done:
            raise Refuse(for_stmt, "accumulator is also used as an ordinary local")
        ctx.types[acc_py] = init_type

        # Iterator and its element type.
        iter_ty = self.infer(for_stmt.iter, ctx)
        if iter_ty[0] != "list":
            raise Refuse(for_stmt, "loop over a non-list value")
        elem_ty = iter_ty[1]
        iter_text = self.expr(for_stmt.iter, ctx)

        # Fresh binders for the accumulator and the loop variable.
        used = set(RESERVED) | set(self.all_function_names) | set(ctx.locals.values())
        acc_binder = unique(ident(acc_py), used)
        if ident(loop_py) == acc_binder:
            loop_binder = unique(ident(loop_py) + "x", used)
        else:
            loop_binder = unique(ident(loop_py), used)
        loop_ctx = ctx.child(binders={loop_py: loop_binder, acc_py: acc_binder})
        loop_ctx.binders_types[loop_py] = elem_ty
        loop_ctx.binders_types[acc_py] = init_type

        body_expr = self.loop_steps(for_stmt.body, acc_binder, acc_py, init_type, loop_ctx,
                                    for_stmt)
        fold = f"fold lam {acc_binder} {loop_binder} {body_expr} {init_expr} {iter_text}"

        ret = after[0]
        ret_ctx = ctx.child()
        ret_ctx.types[acc_py] = init_type
        ret_ctx.subst[acc_py] = (fold, init_type)
        result = self.return_expr(ret, ret_ctx, info.ret)
        return lines, result

    def loop_nodes(self, stmts):
        for stmt in stmts:
            yield stmt
            if isinstance(stmt, ast.If):
                yield from self.loop_nodes(stmt.body)
                yield from self.loop_nodes(stmt.orelse)
            elif isinstance(stmt, (ast.For, ast.While, ast.FunctionDef)):
                raise Refuse(stmt, "nested loop or function in a loop body")

    def loop_steps(self, stmts, acc_name, acc_py, acc_ty, ctx, owner):
        current = acc_name
        for stmt in stmts:
            if self.is_docstring(stmt) or isinstance(stmt, ast.Pass):
                continue
            if isinstance(stmt, ast.Assign):
                if len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Name) \
                        or stmt.targets[0].id != acc_py:
                    raise Refuse(stmt, "loop body assigns something other than the accumulator")
                if stmt.value is None:
                    raise Refuse(stmt, "assignment without a value")
                ctx.subst[acc_py] = (current, acc_ty)
                text = self.expr(stmt.value, ctx, acc_ty)
                current = self.coerce(text, self.infer(stmt.value, ctx, acc_ty), acc_ty, stmt)
                continue
            if isinstance(stmt, ast.AugAssign):
                if not isinstance(stmt.target, ast.Name) or stmt.target.id != acc_py:
                    raise Refuse(stmt, "loop body updates something other than the accumulator")
                if not isinstance(stmt.op, (ast.Add, ast.Sub, ast.Mult)):
                    raise Refuse(stmt, "unsupported accumulator update")
                op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[type(stmt.op)]
                ctx.subst[acc_py] = (current, acc_ty)
                right = self.expr(stmt.value, ctx)
                right_ty = self.infer(stmt.value, ctx)
                left = current
                target = ("f64",) if ("f64",) in (acc_ty, right_ty) else ("i64",)
                if not self.numeric(acc_ty) or not self.numeric(right_ty):
                    raise Refuse(stmt, "accumulator update is not numeric")
                if target != acc_ty:
                    raise Refuse(stmt, "accumulator changes numeric type")
                left = self.coerce_num(left, acc_ty, target)
                right = self.coerce_num(right, right_ty, target)
                current = f"{op} {left} {right}"
                continue
            if isinstance(stmt, ast.If):
                if stmt.orelse:
                    ctx.subst[acc_py] = (current, acc_ty)
                    cond = self.condition(stmt.test, ctx)
                    then = self.loop_steps(stmt.body, current, acc_py, acc_ty, ctx, stmt)
                    other = self.loop_steps(stmt.orelse, current, acc_py, acc_ty, ctx, stmt)
                    current = f"if {cond} {then} {other}"
                else:
                    ctx.subst[acc_py] = (current, acc_ty)
                    cond = self.condition(stmt.test, ctx)
                    then = self.loop_steps(stmt.body, current, acc_py, acc_ty, ctx, stmt)
                    current = f"if {cond} {then} {current}"
                continue
            raise Refuse(stmt, f"unsupported statement in a loop body: {type(stmt).__name__}")
        return current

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
        out = []
        for info in sorted(self.functions, key=lambda i: i.name):
            out.extend(self.translate_function(info))
        return "\n".join(out) + "\n"

    def check_import(self, stmt):
        if isinstance(stmt, ast.ImportFrom):
            if stmt.module == "typing" and stmt.level == 0:
                return
            bound = [alias.asname or alias.name for alias in stmt.names]
            if all(name not in self.loaded for name in bound):
                return
            raise Refuse(stmt, "import other than from typing")
        bound = [alias.asname or alias.name.split(".")[0] for alias in stmt.names]
        if all(name not in self.loaded for name in bound):
            return
        raise Refuse(stmt, "import other than typing")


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


def translate_source(source):
    return Translator(source).translate()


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
