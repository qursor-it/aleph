"""Offline tests for the Python-to-Aleph translator.

    python3 -m unittest experiments/tools/py2aleph/test_py2aleph.py -v

Every fixture that translates is also handed to the real compiler:
`aleph check FILE --json` must be clean and `aleph test FILE` must pass.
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
import py2aleph  # noqa: E402

ALEPH = os.environ.get(
    "ALEPH",
    str(pathlib.Path(__file__).resolve().parents[3] / "target" / "debug" / "aleph"),
)
TRANSLATOR = HERE / "py2aleph.py"

# Each entry is a small, self-contained program in the supported subset.
FIXTURES = {
    "int_arithmetic": '''
def add(x: int, y: int) -> int:
    """Add two integers.
    >>> add(2, 3)
    5
    >>> add(-1, 1)
    0
    """
    return x + y
''',
    "float_arithmetic": '''
def average(x: float, y: float) -> float:
    """Average of two floats.
    >>> average(1.0, 3.0)
    2.0
    """
    return (x + y) / 2.0
''',
    "bool_logic": '''
def only_a(a: bool, b: bool) -> bool:
    """True when a is true and b is not.
    >>> only_a(True, False)
    True
    >>> only_a(True, True)
    False
    """
    return a and not b
''',
    "if_elif_else": '''
def classify(n: int) -> str:
    """Classify an integer.
    >>> classify(-1)
    'neg'
    >>> classify(0)
    'zero'
    >>> classify(4)
    'pos'
    """
    if n < 0:
        return "neg"
    elif n == 0:
        return "zero"
    else:
        return "pos"
''',
    "if_expression": '''
def pick(flag: bool, a: int, b: int) -> int:
    """Pick a or b.
    >>> pick(True, 1, 2)
    1
    >>> pick(False, 1, 2)
    2
    """
    return a if flag else b
''',
    "string_literal": '''
def greet(name: str) -> str:
    """Greet someone.
    >>> greet('bob')
    'hi bob'
    """
    return "hi " + name
''',
    "list_literal_index": '''
from typing import List


def first(xs: List[int]) -> int:
    """First element.
    >>> first([5, 6])
    5
    """
    return xs[0]
''',
    "slice_constant_and_name": '''
from typing import List


def middle(xs: List[int], k: int) -> List[int]:
    """Drop the first and the last k elements.
    >>> middle([1, 2, 3, 4], 1)
    [2, 3]
    """
    return xs[1:len(xs) - k]
''',
    "builtins_numeric": '''
from typing import List


def combine(xs: List[int]) -> int:
    """A little of len, sum, abs, min and max.
    >>> combine([1, -2, 3])
    11
    """
    return len(xs) + sum(xs) + abs(-1) + min(2, 3) + max(2, 3)
''',
    "sorted_and_reversed": '''
from typing import List


def arrange(xs: List[int]) -> List[int]:
    """Sort, then reverse.
    >>> arrange([3, 1, 2])
    [3, 2, 1]
    """
    return reversed(sorted(xs))
''',
    "show_int": '''
def label(n: int) -> str:
    """Render an integer as text.
    >>> label(42)
    'n=42'
    """
    return "n=" + str(n)
''',
    "int_float_literals": '''
def convert(flag: bool) -> int:
    """int() on a bool and on a literal string.
    >>> convert(True)
    8
    """
    return int(flag) + int("7")
''',
    "sorted_key": '''
from typing import List


def by_abs(xs: List[int]) -> List[int]:
    """Sort by absolute value.
    >>> by_abs([-3, 1, 2])
    [1, 2, -3]
    """
    return sorted(xs, key=lambda x: abs(x))
''',
    "range_fold": '''
def sum_to(n: int) -> int:
    """Sum 0 .. n-1.
    >>> sum_to(4)
    6
    """
    total = 0
    for i in range(0, n):
        total = total + i
    return total
''',
    "list_fold": '''
from typing import List


def total(xs: List[int]) -> int:
    """Sum a list.
    >>> total([1, 2, 3])
    6
    """
    acc = 0
    for x in xs:
        acc += x
    return acc
''',
    "map_comprehension": '''
from typing import List


def double_all(xs: List[int]) -> List[int]:
    """Double every element.
    >>> double_all([1, 2])
    [2, 4]
    """
    return [x * 2 for x in xs]
''',
    "filter_comprehension": '''
from typing import List


def big(xs: List[int]) -> List[int]:
    """Keep elements greater than ten.
    >>> big([1, 11, 20])
    [11, 20]
    """
    return [x for x in xs if x > 10]
''',
    "immutable_lets": '''
def scaled(n: int) -> int:
    """Use two immutable locals.
    >>> scaled(3)
    10
    """
    a = n + 1
    b = a + 1
    return b * 2
''',
    "nested_function": '''
def twice(n: int) -> int:
    """Call a nested helper.
    >>> twice(3)
    6
    """
    def inner(x: int) -> int:
        """Add x to itself.
        >>> inner(2)
        4
        """
        return x + x
    return inner(n)
''',
    "optional_value": '''
from typing import Optional


def maybe(n: int) -> Optional[int]:
    """Some n, unless n is zero.
    >>> maybe(0)
    None
    >>> maybe(3)
    3
    """
    if n == 0:
        return None
    return n
''',
    "call_helper": '''
def inc(n: int) -> int:
    """Increment.
    >>> inc(1)
    2
    """
    return n + 1


def twice_inc(n: int) -> int:
    """Increment twice through a helper.
    >>> twice_inc(1)
    3
    """
    return inc(inc(n))
''',
    "modulo_positive_constant": '''
def last_digit(n: int) -> int:
    """Python modulo, including negative inputs.
    >>> last_digit(-37)
    3
    """
    return n % 10
''',
    "any_all": '''
from typing import List


def mixed(xs: List[int]) -> bool:
    """Any negative and all non-zero.
    >>> mixed([1, -2])
    True
    >>> mixed([0, -2])
    False
    """
    return any(x < 0 for x in xs) and all(x != 0 for x in xs)
''',
    "conditional_fold": '''
from typing import List


def count_pos(xs: List[int]) -> int:
    """Count positive elements.
    >>> count_pos([1, -2, 3])
    2
    """
    total = 0
    for x in xs:
        if x > 0:
            total += 1
    return total
''',
}

# (source, node type, fragment of the reason)
REFUSALS = [
    ('''
def loop(n: int) -> int:
    """Count down.
    >>> loop(3)
    0
    """
    while n > 0:
        n = n - 1
    return n
''', "While", "loop"),
    ('''
def reassign(n: int) -> int:
    """Add two.
    >>> reassign(1)
    3
    """
    n = n + 1
    n = n + 1
    return n
''', "Assign", "reassigned"),
    ('''
from typing import Tuple


def pair(n: int) -> Tuple[int, int]:
    """A pair.
    >>> pair(1)
    (1, 1)
    """
    return (n, n)
''', "Subscript", "annotation"),
    ('''
def no_examples(n: int) -> int:
    return n + 1
''', "FunctionDef", "no examples"),
    ('''
from typing import List


def distinct(xs: List[int]) -> int:
    """How many distinct values.
    >>> distinct([1, 1])
    1
    """
    return len(set(xs))
''', "Call", "unsupported call to set"),
    ('''
def half(n: int) -> float:
    """Half, as a float.
    >>> half(4)
    2.0
    """
    return n / 2
''', "BinOp", "integer true division"),
    ('''
def mod(n: int, k: int) -> int:
    """Remainder.
    >>> mod(7, 3)
    1
    """
    return n % k
''', "BinOp", "positive constant divisor"),
    ('''
def shout(s: str) -> str:
    """Uppercase.
    >>> shout('ab')
    'AB'
    """
    return s.upper()
''', "Call", "direct calls"),
    ('''
def untyped(x) -> int:
    """Needs a hint.
    >>> untyped(1)
    1
    """
    return x
''', "FunctionDef", "without a type annotation"),
]


class TranslateTest(unittest.TestCase):
    maxDiff = None

    def compile_and_test(self, source):
        aleph = py2aleph.translate_source(source)
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "solution.aph"
            path.write_text(aleph, encoding="utf-8")
            check = subprocess.run([ALEPH, "check", str(path), "--json"],
                                   capture_output=True, text=True, timeout=20)
            self.assertEqual(check.returncode, 0,
                             f"check failed for fixture:\n{aleph}\n{check.stdout}{check.stderr}")
            # Canonical output: no F001 warning either.
            diagnostics = [json.loads(line) for line in check.stdout.splitlines() if line.strip()]
            self.assertFalse(diagnostics,
                             f"compiler diagnostics for fixture:\n{aleph}\n{check.stdout}")
            test = subprocess.run([ALEPH, "test", str(path), "--json"],
                                  capture_output=True, text=True, timeout=20)
            self.assertEqual(test.returncode, 0,
                             f"test failed for fixture:\n{aleph}\n{test.stdout}{test.stderr}")
        return aleph

    def test_every_fixture_translates_checks_and_tests(self):
        for name, source in FIXTURES.items():
            with self.subTest(fixture=name):
                aleph = self.compile_and_test(source)
                self.assertTrue(aleph.startswith("fn "), aleph)
                self.assertIn(" ex ", aleph)

    def test_refusals_exit_three_with_one_json_line(self):
        for source, node, reason in REFUSALS:
            with self.subTest(reason=reason):
                with tempfile.TemporaryDirectory() as tmp:
                    path = pathlib.Path(tmp) / "bad.py"
                    path.write_text(source, encoding="utf-8")
                    proc = subprocess.run([sys.executable, str(TRANSLATOR), str(path)],
                                          capture_output=True, text=True, timeout=20)
                self.assertEqual(proc.returncode, 3, proc.stderr)
                lines = [line for line in proc.stderr.splitlines() if line.strip()]
                self.assertEqual(len(lines), 1, proc.stderr)
                payload = json.loads(lines[0])
                self.assertEqual(payload["error"], "not translatable")
                self.assertEqual(payload["node"], node)
                self.assertIn(reason, payload["why"])
                self.assertIsInstance(payload["line"], int)

    def test_cli_success_prints_source_and_exits_zero(self):
        source = FIXTURES["int_arithmetic"]
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "ok.py"
            path.write_text(source, encoding="utf-8")
            proc = subprocess.run([sys.executable, str(TRANSLATOR), str(path)],
                                  capture_output=True, text=True, timeout=20)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("fn add x:i64 y:i64 -> i64", proc.stdout)
        self.assertEqual(proc.stderr, "")

    def test_names_avoid_builtins(self):
        source = '''
def use_sum(sum: int) -> int:
    """A parameter named sum must be renamed.
    >>> use_sum(2)
    3
    """
    return sum + 1
'''
        aleph = self.compile_and_test(source)
        self.assertIn("sumx:i64", aleph)
        self.assertIn("+ sumx 1", aleph)


if __name__ == "__main__":
    unittest.main()
