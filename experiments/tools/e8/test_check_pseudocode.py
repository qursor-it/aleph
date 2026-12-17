"""Offline tests for check_pseudocode.py.

Run with system python3:
  cd experiments/tools/e8 && python3 -m unittest -v test_check_pseudocode
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_pseudocode as cp  # noqa: E402

TOOL = HERE / "check_pseudocode.py"

GOOD = (
    "1. Read the input file.\n"
    "2. Keep a map from item to quantity.\n"
    "3. Print the result followed by LF.\n"
)


def write_tree(directory, overrides=None):
    overrides = overrides or {}
    root = pathlib.Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    for task in cp.TASKS:
        text = overrides.get(task, GOOD)
        if text is not None:
            (root / f"{task}.md").write_text(text, encoding="utf-8")
    return root


class CheckTextTest(unittest.TestCase):
    def test_good_text_has_no_problems(self):
        self.assertEqual(cp.check_text(GOOD, "good"), [])

    def test_empty_file_is_rejected(self):
        self.assertEqual(cp.check_text("", "empty"), ["empty: empty file"])

    def test_requires_numbered_steps(self):
        problems = cp.check_text("Read the file.\nPrint it.\n", "plain")
        self.assertIn("plain: no numbered steps", problems)

    def test_python_keywords_used_as_code_are_rejected(self):
        for keyword_line in ("1. def solve(x) returns x", "1. import sys",
                             "2. use lambda for the key"):
            problems = cp.check_text(keyword_line + "\n", "bad")
            self.assertTrue(
                any("Python keyword" in problem for problem in problems),
                (keyword_line, problems))

    def test_word_containing_keyword_is_not_rejected(self):
        text = "1. The important definition is fine.\n"
        self.assertEqual(cp.check_text(text, "words"), [])

    def test_line_ending_with_colon_is_rejected(self):
        text = "1. Read the file\n2. Steps:\n"
        problems = cp.check_text(text, "colon")
        self.assertEqual(problems, ["colon line 2: line ends with ':'"])

    def test_colon_inside_a_line_is_allowed(self):
        text = "1. Write ITEM:QTY for each item.\n"
        self.assertEqual(cp.check_text(text, "inline"), [])

    def test_sixty_lines_pass_and_sixty_one_fail(self):
        sixty = "1. Step.\n" * 60
        self.assertEqual(cp.check_text(sixty, "sixty"), [])
        sixty_one = sixty + "2. Extra.\n"
        self.assertEqual(cp.check_text(sixty_one, "many"),
                         ["many: 61 lines (limit 60)"])


class CheckDirTest(unittest.TestCase):
    def test_complete_directory_passes_and_cli_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = write_tree(tmp)
            self.assertEqual(cp.check_dir(root), [])
            result = subprocess.run([sys.executable, str(TOOL), str(root)],
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("ok: 50 pseudocode files", result.stdout)

    def test_missing_and_extra_files_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = write_tree(tmp, overrides={"a-algo-islands": None})
            (root / "extra-task.md").write_text(GOOD, encoding="utf-8")
            problems = cp.check_dir(root)
            self.assertIn("a-algo-islands.md: missing", problems)
            self.assertIn("extra-task.md: not one of the 50 E8 hard-suite tasks", problems)

    def test_bad_file_is_reported_by_cli_with_exit_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = write_tree(tmp, overrides={
                "b-json-typed-csv": "1. def parse():\n"})
            result = subprocess.run([sys.executable, str(TOOL), str(root)],
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Python keyword", result.stderr)
            self.assertIn("ends with ':'", result.stderr)

    def test_missing_directory_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = pathlib.Path(tmp) / "nope"
            self.assertEqual(cp.check_dir(missing), [f"{missing}: not a directory"])

    def test_repository_pseudocode_directory_is_clean(self):
        self.assertEqual(cp.check_dir(cp.DEFAULT_DIR), [])
        self.assertEqual(cp.main([]), 0)


if __name__ == "__main__":
    unittest.main()
