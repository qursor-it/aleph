"""Offline tests for the E2 surface converter.

    python3 -m unittest -v test_surface.py
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import surface  # noqa: E402
import roundtrip  # noqa: E402

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
ALEPH = os.environ.get("ALEPH") or str(REPO_ROOT / "target" / "debug" / "aleph")
HAVE_ALEPH = pathlib.Path(ALEPH).is_file()
SURFACE = HERE / "surface.py"

EXPRESSIONS = {
    "call": ("add(1, 2)", "add 1 2"),
    "call_three": ("f(a, b, c)", "f a b c"),
    "call_zero": ("f()", "f"),
    "mul_before_add": ("a + b * c", "+ a * b c"),
    "parens": ("(a + b) * c", "* + a b c"),
    "left_sub": ("a - b - c", "- - a b c"),
    "same_precedence": ("a / b % c", "% / a b c"),
    "compare_after_add": ("a == b + c", "== a + b c"),
    "compare_after_sum": ("a + b == c", "== + a b c"),
    "not_compare": ("not a == b", "not == a b"),
    "not_and": ("not a and b", "and not a b"),
    "and_or": ("a or b and c", "or a and b c"),
    "or_after_and": ("a and b or c", "or and a b c"),
    "neg_name": ("-x", "neg x"),
    "neg_int": ("-3", "-3"),
    "neg_float": ("-3.5", "-3.5"),
    "neg_group": ("-(a + b)", "neg + a b"),
    "neg_mul": ("- x * y", "* neg x y"),
    "neg_right": ("a * -b", "* a neg b"),
    "sub_neg_literal": ("a - -3", "- a -3"),
    "if_expr": ("if(c, a, b)", "if c a b"),
    "if_call_cond": ("if(a == b, c, d)", "if == a b c d"),
    "lambda": ("lam(x, y) => x + y", "lam x y + x y"),
    "lambda_in_call": ("map(lam(x) => x * 2, xs)", "map lam x * x 2 xs"),
    "fnref": ("@inc", "@inc"),
    "list": ("[a, b, c]", "[a b c]"),
    "empty_list": ("[]", "[]"),
    "list_exprs": ("[f(a), b * c]", "[f a * b c]"),
    "field": (".x(p)", ".x p"),
    "field_infix": (".x(p) + d", "+ .x p d"),
    "match_opt": (
        "match(o, some x => x + 1, none => 0)",
        "match o some x + x 1 none 0",
    ),
    "match_res": (
        "match(r, ok x => x, err e => e)",
        "match r ok x x err e e",
    ),
    "match_sum": (
        "match(s, circle r => r * r, dot => 0.0)",
        "match s circle r * r r dot 0.0",
    ),
    "nested_calls": ("print(show(len(xs)))", "print show len xs"),
    "constructor": ("point(1, 2)", "point 1 2"),
    "some": ("some(1)", "some 1"),
    "none": ("none(i64)", "none i64"),
    "call_neg_int": ("f(-3)", "f -3"),
    "call_neg_name": ("f(-x)", "f neg x"),
    "comparison": ("a < b", "< a b"),
    "logic_chain": ("a != b and c >= d", "and != a b >= c d"),
}

LINES = {
    "let": ("let x = f(1)", "let x f 1"),
    "let_indent": (" let x = 1", " let x 1"),
    "do": ("do print(show(x))", "do print show x"),
    "guard": ("guard(a > b, a)", "if > a b a"),
    "guard_indent": (" guard(a > b, a)", " if > a b a"),
    "ex": ("ex add(2, 3) = 5", "ex add 2 3 = 5"),
    "ex_neg": ("ex f(-1) = -2", "ex f -1 = -2"),
    "use": ('use fs.read "data"', 'use fs.read "data"'),
    "type": ("type point x:i64 y:i64", "type point x:i64 y:i64"),
    "fn": ("fn f x:i64 -> i64", "fn f x:i64 -> i64"),
    "doc": (' doc "sum"', ' doc "sum"'),
    "blank": ("", ""),
}

PROGRAMS = {
    "arith": (
        """fn add a:i64 b:i64 -> i64
 ex add(2, 3) = 5
 ex add(-1, 1) = 0
 a + b
fn main -> unit
 do print(show(add(20, 22)))
 nil
""",
        """fn add a:i64 b:i64 -> i64
 ex add 2 3 = 5
 ex add -1 1 = 0
 + a b
fn main -> unit
 do print show add 20 22
 nil
""",
    ),
    "guard": (
        """fn max2 a:i64 b:i64 -> i64
 ex max2(1, 2) = 2
 ex max2(3, 2) = 3
 guard(a >= b, a)
 b
""",
        """fn max2 a:i64 b:i64 -> i64
 ex max2 1 2 = 2
 ex max2 3 2 = 3
 if >= a b a
 b
""",
    ),
    "lambda": (
        """fn doubled xs:list i64 -> list i64
 ex doubled([1, 2, 3]) = [2, 4, 6]
 map(lam(x) => x * 2, xs)
fn main -> unit
 do print(show(doubled([1, 2, 3])))
 nil
""",
        """fn doubled xs:list i64 -> list i64
 ex doubled [1 2 3] = [2 4 6]
 map lam x * x 2 xs
fn main -> unit
 do print show doubled [1 2 3]
 nil
""",
    ),
    "match": (
        """fn bump o:opt i64 -> i64
 ex bump(some(5)) = 6
 ex bump(none(i64)) = 0
 match(o, some x => x + 1, none => 0)
""",
        """fn bump o:opt i64 -> i64
 ex bump some 5 = 6
 ex bump none i64 = 0
 match o some x + x 1 none 0
""",
    ),
    "result": (
        """use fs.read "data"
fn total s:str -> res i64 str
 ex total("1 2") = ok(3)
 let ns = try(mapr(lam(t) => okor(int(t), t), fields(s)))
 ok(sum(ns))
fn main -> unit
 do print("hi")
 nil
""",
        """use fs.read "data"
fn total s:str -> res i64 str
 ex total "1 2" = ok 3
 let ns try mapr lam t okor int t t fields s
 ok sum ns
fn main -> unit
 do print "hi"
 nil
""",
    ),
    "record": (
        """type point x:i64 y:i64
fn shift p:point d:i64 -> point
 ex shift(point(1, 2), 10) = point(11, 2)
 point(.x(p) + d, .y(p))
fn main -> unit
 let p = shift(point(1, 2), 10)
 do print(show(.x(p)))
 do print(show(.y(p)))
 nil
""",
        """type point x:i64 y:i64
fn shift p:point d:i64 -> point
 ex shift point 1 2 10 = point 11 2
 point + .x p d .y p
fn main -> unit
 let p shift point 1 2 10
 do print show .x p
 do print show .y p
 nil
""",
    ),
}


def run_aleph(*args):
    return subprocess.run(
        [ALEPH] + list(args),
        capture_output=True,
        text=True,
        timeout=60,
    )


class ExpressionTest(unittest.TestCase):
    def test_expressions(self):
        for name, (source, expected) in EXPRESSIONS.items():
            with self.subTest(name=name):
                self.assertEqual(surface.convert(source), expected)

    def test_lines(self):
        for name, (source, expected) in LINES.items():
            with self.subTest(name=name):
                self.assertEqual(surface.convert_line(source, 1), expected)

    def test_line_numbers_are_preserved(self):
        source = "fn f -> i64\n\n f()\n"
        self.assertEqual(surface.convert(source), "fn f -> i64\n\n f\n")


class CliTest(unittest.TestCase):
    def call(self, text):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory, "input.surf")
            path.write_text(text, encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(SURFACE), "to-prefix", str(path)],
                capture_output=True,
                text=True,
                timeout=60,
            )

    def test_success(self):
        result = self.call("f(a, b)\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "f a b\n")
        self.assertEqual(result.stderr, "")

    def test_error_line_and_column(self):
        result = self.call("f(a, b)\n\nadd(1,\n")
        self.assertEqual(result.returncode, 3)
        payload = json.loads(result.stderr)
        self.assertEqual(payload["error"], "surface syntax")
        self.assertEqual(payload["line"], 3)
        self.assertGreaterEqual(payload["col"], 1)
        self.assertTrue(payload["why"])

    def test_unterminated_string(self):
        result = self.call('f("abc)\n')
        self.assertEqual(result.returncode, 3)
        payload = json.loads(result.stderr)
        self.assertEqual(payload["line"], 1)
        self.assertEqual(payload["col"], 3)


@unittest.skipUnless(HAVE_ALEPH, "aleph binary not found; set ALEPH")
class ToSurfaceCliTest(unittest.TestCase):
    def test_to_surface(self):
        path = REPO_ROOT / "tests" / "aph" / "explain_lam.aph"
        result = subprocess.run(
            [sys.executable, str(SURFACE), "to-surface", str(path)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ex above([1, 5], 2) = [5]", result.stdout)


@unittest.skipUnless(HAVE_ALEPH, "aleph binary not found; set ALEPH")
class RoundTripTest(unittest.TestCase):
    def test_golden_sample(self):
        result = roundtrip.run(limit=30, aleph=ALEPH)
        self.assertGreater(result["total"], 0)
        self.assertEqual(result["failures"], [])


@unittest.skipUnless(HAVE_ALEPH, "aleph binary not found; set ALEPH")
class FullProgramTest(unittest.TestCase):
    def test_programs(self):
        for name, (source, expected) in PROGRAMS.items():
            with self.subTest(name=name):
                converted = surface.convert(source)
                self.assertEqual(converted, expected)
                with tempfile.TemporaryDirectory() as directory:
                    path = pathlib.Path(directory, name + ".aph")
                    path.write_text(converted, encoding="utf-8")

                    check = run_aleph("check", str(path), "--json")
                    self.assertEqual(
                        check.returncode, 0, check.stdout + check.stderr
                    )
                    for line in check.stdout.splitlines():
                        if not line.strip():
                            continue
                        diagnostic = json.loads(line)
                        self.assertNotEqual(diagnostic.get("code"), "F001")
                        self.assertNotEqual(diagnostic.get("severity"), "warning")

                    formatted = run_aleph("fmt", str(path))
                    self.assertEqual(
                        formatted.returncode, 0, formatted.stdout + formatted.stderr
                    )
                    self.assertEqual(formatted.stdout, converted)

                    tested = run_aleph("test", str(path))
                    self.assertEqual(
                        tested.returncode, 0, tested.stdout + tested.stderr
                    )


if __name__ == "__main__":
    unittest.main()
