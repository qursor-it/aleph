#!/usr/bin/env python3
"""Offline tests for the variant-P prompt (T-103).

`llms-parens.txt` must be `llms.txt` plus exactly one short paragraph about
optional grouping parentheses, and its fenced examples must still compile with
the ADR-0055 compiler.
"""
import difflib
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = ROOT / "llms.txt"
VARIANT = HERE / "llms-parens.txt"
ALEPH = os.environ.get("ALEPH", str(ROOT / "target" / "debug" / "aleph"))


def fenced_blocks(text):
    return re.findall(r"```\n(.*?)```", text, re.S)


class LlmsParensTest(unittest.TestCase):
    def setUp(self):
        self.base = BASE.read_text()
        self.variant = VARIANT.read_text()

    def test_variant_is_base_plus_one_insertion(self):
        ops = [op for op in difflib.SequenceMatcher(
            None, self.base.splitlines(), self.variant.splitlines()).get_opcodes()
            if op[0] != "equal"]
        self.assertEqual([op[0] for op in ops], ["insert"], ops)
        self.assertEqual(len(ops), 1, ops)

    def test_insertion_is_short_and_about_parentheses(self):
        sm = difflib.SequenceMatcher(
            None, self.base.splitlines(), self.variant.splitlines())
        inserted = [op for op in sm.get_opcodes() if op[0] == "insert"][0]
        text = "\n".join(self.variant.splitlines()[inserted[3]:inserted[4]])
        self.assertLessEqual(len(text), 400, text)
        self.assertIn("(", text)
        self.assertIn("aleph fmt", text)
        self.assertIn("sort [3 1 2]", text)

    def test_insertion_follows_the_expression_rules(self):
        self.assertIn("### 5.0 Optional grouping parentheses", self.variant)
        self.assertLess(self.variant.index("### 5.0 Optional grouping parentheses"),
                        self.variant.index("### 5.1 Builtins"))

    def test_fenced_examples_are_base_examples(self):
        self.assertEqual(fenced_blocks(self.variant), fenced_blocks(self.base))

    def test_fenced_examples_check_clean(self):
        if not os.path.exists(ALEPH):
            self.skipTest("compiler binary not built")
        blocks = fenced_blocks(self.variant)
        self.assertEqual(len(blocks), 10)
        for i, block in enumerate(blocks):
            with tempfile.NamedTemporaryFile("w", suffix=".aph",
                                             delete=False) as fh:
                fh.write(block)
                path = fh.name
            try:
                run = subprocess.run([ALEPH, "check", path],
                                     capture_output=True, text=True,
                                     timeout=30)
            finally:
                os.unlink(path)
            self.assertEqual(run.returncode, 0, f"block {i}:\n{run.stdout}{run.stderr}")


if __name__ == "__main__":
    unittest.main()
