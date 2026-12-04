#!/usr/bin/env python3
"""Offline tests for the variant-P2 prompt (T-105).

`llms-parens2.txt` is `llms-parens.txt` with the §5.0 paragraph saying that
grouping parentheses are the recommended style and with every Aleph example
line rewritten so a nested call that is an argument is wrapped in parentheses.
The rewritten examples must still compile and `aleph fmt` must give back the
original, canonical line.
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = HERE / "llms-parens.txt"
VARIANT = HERE / "llms-parens2.txt"
ALEPH = os.environ.get("ALEPH", str(ROOT / "target" / "debug" / "aleph"))

BLOCK = re.compile(r"```\n(.*?)```", re.S)
BASE_PARA = (
    "### 5.0 Optional grouping parentheses\n"
    "Parentheses may group any argument to make a nested call easier to write, "
    "e.g. `print (show (sort [3 1 2]))`. They only group, never change meaning, "
    "and are not canonical: `aleph fmt` removes them, so the rule above describes "
    "the canonical text.\n"
)


def blocks(text):
    return BLOCK.findall(text)


def without_blocks(text):
    return BLOCK.sub("@@BLOCK@@", text)


def without_para(text):
    return text.replace(
        text[text.index("### 5.0 "):text.index("### 5.1 Builtins")], "@@PARA@@\n")


class LlmsParens2Test(unittest.TestCase):
    def setUp(self):
        self.base = BASE.read_text()
        self.variant = VARIANT.read_text()
        self.base_blocks = blocks(self.base)
        self.variant_blocks = blocks(self.variant)

    def test_blocks_are_paired(self):
        self.assertEqual(len(self.base_blocks), 10)
        self.assertEqual(len(self.variant_blocks), len(self.base_blocks))

    def test_only_examples_and_the_paragraph_changed(self):
        self.assertEqual(
            without_para(without_blocks(self.variant)),
            without_para(without_blocks(self.base)))

    def test_paragraph_recommends_parentheses(self):
        para = self.variant[
            self.variant.index("### 5.0 "):self.variant.index("### 5.1 Builtins")]
        self.assertIn("recommended", para)
        self.assertIn("(show (sort [3 1 2]))", para)
        self.assertIn("aleph fmt", para)
        self.assertLessEqual(len(para), 450)

    def test_changed_lines_add_grouping_parentheses(self):
        changed = 0
        for old, new in zip(self.base_blocks, self.variant_blocks):
            for a, b in zip(old.splitlines(), new.splitlines()):
                if a == b:
                    continue
                changed += 1
                self.assertGreater(b.count("("), a.count("("),
                                   f"{a!r} -> {b!r}")
                self.assertEqual(b.count("("), b.count(")"), b)
        self.assertGreater(changed, 20)

    def test_fenced_examples_check_clean(self):
        if not os.path.exists(ALEPH):
            self.skipTest("compiler binary not built")
        for i, block in enumerate(self.variant_blocks):
            run = self._run(["check"], block)
            self.assertEqual(run.returncode, 0,
                             f"block {i}:\n{run.stdout}{run.stderr}")

    def test_fmt_restores_the_original_example(self):
        if not os.path.exists(ALEPH):
            self.skipTest("compiler binary not built")
        for i, (old, new) in enumerate(
                zip(self.base_blocks, self.variant_blocks)):
            run = self._run(["fmt"], new)
            self.assertEqual(run.returncode, 0,
                             f"block {i}:\n{run.stdout}{run.stderr}")
            self.assertEqual(run.stdout, old, f"block {i}")

    def _run(self, command, content):
        with tempfile.NamedTemporaryFile("w", suffix=".aph",
                                         delete=False) as fh:
            fh.write(content)
            path = fh.name
        try:
            return subprocess.run([ALEPH] + command + [path],
                                  capture_output=True, text=True, timeout=60)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
