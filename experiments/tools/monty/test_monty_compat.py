"""Offline tests for monty_compat.py.

Run with system python3 (pure stdlib tests; Monty-backed tests skip):
  cd experiments/tools/monty && python3 -m unittest -v test_monty_compat

Run with the Monty venv for every test, including the fixture programs in Monty:
  cd experiments/tools/monty && ~/opt/monty-venv/bin/python -m unittest -v test_monty_compat
"""
import json
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import monty_compat as mc  # noqa: E402

FIXTURES = HERE / "fixtures"
PROBLEM = {
    "task_id": "HumanEval/0",
    "prompt": "",
    "entry_point": "add",
    "test": "def check(candidate):\n    assert candidate(2, 3) == 5\n",
}

try:
    import pydantic_monty  # noqa: F401

    HAVE_MONTY = True
except ImportError:
    HAVE_MONTY = False


def fixture(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def write_jsonl(directory, name, records):
    path = pathlib.Path(directory) / name
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")
    return str(path)


def he_record(name, rep, first_code, final_code, first="pass", final="pass"):
    return {
        "name": name,
        "task_id": f"HumanEval/{name}",
        "rep": rep,
        "lang": "python",
        "rounds": [
            {"round": 1, "code": first_code, "hidden": first},
            {"round": 2, "code": final_code, "hidden": final},
        ],
        "first": first,
        "final": final,
    }


class FakeMonty:
    def __init__(self, outcomes):
        self.outcomes = outcomes

    def run_humaneval(self, code, problem):
        return self.outcomes[code]

    def run_program(self, code):
        return self.outcomes[code]


class ClassifyFailureTest(unittest.TestCase):
    def test_four_card_causes_and_other(self):
        self.assertEqual(
            mc.classify_failure("MontySyntaxError", "SyntaxError", "SyntaxError: invalid syntax"),
            ("unsupported syntax", "SyntaxError: invalid syntax"),
        )
        self.assertEqual(
            mc.classify_failure(
                "MontyRuntimeError",
                "NotImplementedError",
                "NotImplementedError: The monty syntax parser does not yet support the 'del' statement",
            ),
            (
                "unsupported syntax",
                "NotImplementedError: The monty syntax parser does not yet support the 'del' statement",
            ),
        )
        self.assertEqual(
            mc.classify_failure(
                "MontyRuntimeError", "ModuleNotFoundError", "ModuleNotFoundError: No module named 'operator'"
            ),
            ("missing stdlib module", "ModuleNotFoundError: No module named 'operator'"),
        )
        self.assertEqual(
            mc.classify_failure(
                "MontyRuntimeError", "NameError", "NameError: name 'bytearray' is not defined"
            ),
            ("missing builtin", "NameError: name 'bytearray' is not defined"),
        )
        self.assertEqual(
            mc.classify_failure(
                "MontyRuntimeError", "PermissionError", "PermissionError: Permission denied: '/x'"
            ),
            ("I/O", "PermissionError: Permission denied: '/x'"),
        )
        self.assertEqual(
            mc.classify_failure(
                "MontyRuntimeError", "AssertionError", "AssertionError: assert 0 == 5"
            ),
            ("tests failed", "AssertionError: assert 0 == 5"),
        )
        self.assertEqual(
            mc.classify_failure(
                "MontyRuntimeError", "TypeError", "TypeError: callable replacement is not yet supported in re.sub()"
            ),
            ("other runtime error", "TypeError: callable replacement is not yet supported in re.sub()"),
        )
        self.assertEqual(
            mc.classify_failure(
                "MontyRuntimeError", "NameError", "NameError: name 'undefined_program_name' is not defined"
            ),
            ("other runtime error", "NameError: name 'undefined_program_name' is not defined"),
        )
        self.assertEqual(
            mc.classify_failure("MontyCrashedError", "", "worker died", timed_out=True)[0], "timeout"
        )


class RequiresHostIoTest(unittest.TestCase):
    def test_fixture_programs(self):
        self.assertFalse(mc.requires_host_io(fixture("good_solution.py")))
        self.assertFalse(mc.requires_host_io(fixture("other_runtime.py")))
        self.assertTrue(mc.requires_host_io(fixture("io_open.py")))
        self.assertTrue(mc.requires_host_io(fixture("io_argv.py")))
        self.assertTrue(mc.requires_host_io("x = input()\n"))
        self.assertTrue(mc.requires_host_io("from pathlib import Path\nPath('a').read_text()\n"))
        self.assertTrue(mc.requires_host_io("import os\nos.listdir('.')\n"))
        self.assertTrue(mc.requires_host_io("import sys\nprint(sys.stdin.read())\n"))


class HumanevalAnalysisTest(unittest.TestCase):
    def test_per_log_pooled_counts_and_refusals(self):
        with tempfile.TemporaryDirectory() as directory:
            log1 = write_jsonl(directory, "log1.jsonl", [
                he_record("P1", 1, "good", "good"),
                he_record("P2", 2, "syntax", "mod"),
                he_record("P3", 3, "fail", "tests"),
                he_record("P4", 1, "cpbad", "cpbad", first="wrong", final="wrong"),
            ])
            log2 = write_jsonl(directory, "log2.jsonl", [
                he_record("P1", 1, "good", "good"),
            ])
            outcomes = {
                "good": ("pass", "", ""),
                "syntax": ("refused", "unsupported syntax", "MontySyntaxError: bad"),
                "mod": ("refused", "missing stdlib module", "ModuleNotFoundError: heapq"),
                "fail": ("refused", "other runtime error", "TypeError: re.sub"),
                "tests": ("tests_failed", "tests failed", "AssertionError: assert 0 == 5"),
            }
            report = mc.analyze_humaneval(
                [log1, log2],
                {"HumanEval/P1": PROBLEM, "HumanEval/P2": PROBLEM,
                 "HumanEval/P3": PROBLEM, "HumanEval/P4": PROBLEM},
                lambda code, problem: code != "cpbad",
                FakeMonty(outcomes),
            )
        first_log = report["logs"][0]["kinds"]
        self.assertEqual(first_log["first"]["n"], 4)
        self.assertEqual(first_log["first"]["cpython_pass"], 3)
        self.assertEqual(first_log["first"]["monty_pass"], 1)
        self.assertEqual(first_log["first"]["causes"],
                         {"other runtime error": 1, "unsupported syntax": 1})
        self.assertEqual(len(first_log["first"]["failures"]), 2)
        self.assertAlmostEqual(first_log["first"]["compatibility"], 1 / 3, places=6)
        self.assertEqual(first_log["final"]["causes"], {"missing stdlib module": 1})
        self.assertEqual(first_log["final"]["tests_failed"], 1)
        self.assertEqual(first_log["final"]["tests_failed_programs"][0]["name"], "P3")
        self.assertEqual(first_log["final"]["cpython_mismatches"], 0)
        pooled = report["pooled"]
        self.assertEqual((pooled["first"]["cpython_pass"], pooled["first"]["monty_pass"]), (4, 2))
        self.assertEqual(pooled["first"]["compatibility"], 0.5)
        self.assertFalse(report["criterion"]["met"])
        self.assertFalse(report["criterion"]["first"])
        self.assertFalse(report["criterion"]["final"])

    def test_criterion_holds_at_95_percent_exactly(self):
        with tempfile.TemporaryDirectory() as directory:
            records = []
            outcomes = {}
            for index in range(20):
                code = f"good_{index}"
                name = f"P{index}"
                records.append(he_record(name, 1, code, code))
                outcomes[code] = ("pass", "", "") if index > 0 else (
                    "refused", "missing stdlib module", "ModuleNotFoundError: x")
            log = write_jsonl(directory, "log.jsonl", records)
            problems = {f"HumanEval/P{index}": PROBLEM for index in range(20)}
            report = mc.analyze_humaneval([log], problems, lambda code, problem: True, FakeMonty(outcomes))
        self.assertEqual(report["pooled"]["first"]["monty_pass"], 19)
        self.assertEqual(report["pooled"]["first"]["cpython_pass"], 20)
        self.assertTrue(report["criterion"]["first"])
        self.assertTrue(report["criterion"]["final"])
        self.assertTrue(report["criterion"]["met"])

    def test_real_cpython_runner_on_fixture_programs(self):
        self.assertTrue(mc.cpython_passes_humaneval(fixture("good_solution.py"), PROBLEM, timeout=5))
        self.assertFalse(mc.cpython_passes_humaneval(fixture("wrong_solution.py"), PROBLEM, timeout=5))
        self.assertFalse(mc.cpython_passes_humaneval(fixture("syntax_error.py"), PROBLEM, timeout=5))

    def test_load_humaneval_log_filters_lang_and_sorts(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_jsonl(directory, "mixed.jsonl", [
                he_record("Z", 2, "z", "z"),
                dict(he_record("A", 1, "a", "a"), lang="aleph"),
                he_record("B", 1, "b", "b"),
            ])
            entries = mc.load_humaneval_log(path)
            self.assertEqual([(entry["name"], entry["rep"]) for entry in entries],
                             [("B", 1), ("Z", 2)])


class HardAnalysisTest(unittest.TestCase):
    def test_load_hard_log_groups_rounds_and_takes_first_and_final(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_jsonl(directory, "hard.jsonl", [
                {"event": "round", "task": "t1", "seed": 1, "round": 2, "program": "final2",
                 "passed": True, "condition": "python"},
                {"event": "round", "task": "t1", "seed": 1, "round": 1, "program": "first1",
                 "passed": False, "condition": "python"},
                {"event": "round", "task": "t1", "seed": 2, "round": 1, "program": "only",
                 "passed": True, "condition": "python"},
                {"event": "round", "task": "t1", "seed": 3, "round": 1, "program": "aleph",
                 "passed": True, "condition": "aleph-llms"},
                {"event": "summary", "task": "t1", "seed": 1, "passed": True},
            ])
            entries = mc.load_hard_log(path)
        self.assertEqual([(entry["task"], entry["seed"]) for entry in entries], [("t1", 1), ("t1", 2)])
        first = entries[0]
        self.assertEqual(first["first"]["code"], "first1")
        self.assertFalse(first["first"]["logged_pass"])
        self.assertEqual(first["final"]["code"], "final2")
        self.assertTrue(first["final"]["logged_pass"])
        self.assertEqual(entries[1]["first"]["code"], "only")

    def test_analyze_hard_counts_host_io_separately(self):
        with tempfile.TemporaryDirectory() as directory:
            log = write_jsonl(directory, "hard.jsonl", [
                {"event": "round", "task": "t1", "seed": 1, "round": 1, "program": "io_prog",
                 "passed": True, "condition": "python"},
                {"event": "round", "task": "t1", "seed": 2, "round": 1, "program": "pure_prog",
                 "passed": True, "condition": "python"},
                {"event": "round", "task": "t1", "seed": 3, "round": 1, "program": "early_prog",
                 "passed": True, "condition": "python"},
                {"event": "round", "task": "t1", "seed": 4, "round": 1, "program": "cpbad",
                 "passed": False, "condition": "python"},
            ])
            outcomes = {
                "io_prog": ("refused", "I/O", "PermissionError: Permission denied"),
                "pure_prog": ("pass", "", ""),
                "early_prog": ("pass", "", ""),
                "cpbad": ("pass", "", ""),
            }
            report = mc.analyze_hard(
                [log],
                str(HERE),
                lambda task_dir, code: code != "cpbad",
                FakeMonty(outcomes),
                requires_runner=lambda code: code in ("io_prog", "early_prog"),
            )
        stats = report["pooled"]["first"]
        self.assertEqual((stats["n"], stats["cpython_pass"]), (4, 3))
        self.assertEqual(stats["requires_host_io"], 2)
        self.assertEqual(stats["needs_host_io"], 2)
        self.assertEqual(stats["monty_pass"], 1)
        self.assertEqual(stats["causes"], {"I/O": 1, "no host inputs": 1})
        self.assertEqual(stats["cpython_mismatches"], 0)

    def test_real_hard_cpython_runner_on_fixture_task(self):
        with tempfile.TemporaryDirectory() as directory:
            task_dir = pathlib.Path(directory) / "t1"
            task_dir.mkdir()
            (task_dir / "task.json").write_text(json.dumps({
                "id": "t1", "category": "text", "statement": "print ok",
                "bash_natural": False, "files": {"read": [], "write": []},
            }), encoding="utf-8")
            (task_dir / "tests.json").write_text(json.dumps([
                {"name": "a", "args": [], "stdout": "ok\n", "exit_code": 0},
                {"name": "b", "args": [], "stdout": "ok\n", "exit_code": 0},
            ]), encoding="utf-8")
            self.assertTrue(mc.hard_cpython_passes(task_dir, "print('ok')\n"))
            self.assertFalse(mc.hard_cpython_passes(task_dir, "print('no')\n"))


class RenderMarkdownTest(unittest.TestCase):
    def test_markdown_has_tables_criterion_and_causes(self):
        with tempfile.TemporaryDirectory() as directory:
            log = write_jsonl(directory, "log.jsonl", [
                he_record("P1", 1, "good", "bad"),
            ])
            outcomes = {
                "good": ("pass", "", ""),
                "bad": ("refused", "missing stdlib module", "ModuleNotFoundError: heapq"),
            }
            report = mc.build_report(
                [log], [], {"HumanEval/P1": PROBLEM}, str(HERE),
                FakeMonty(outcomes),
                cpython_he=lambda code, problem: True,
            )
        markdown = mc.render_markdown(report)
        self.assertIn("## HumanEval (pure code)", markdown)
        self.assertIn("| **pooled** | first | 1 | 1 | 1 | 100.00% | - |", markdown)
        self.assertIn("missing stdlib module", markdown)
        self.assertIn("ModuleNotFoundError: heapq", markdown)
        self.assertIn("Criterion: first holds, final does not hold -> NOT MET.", markdown)


@unittest.skipUnless(HAVE_MONTY, "pydantic_monty is only importable in the Monty venv")
class MontyRunnerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner = mc.MontyRunner(workers=1, timeout=5)
        cls.runner.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.runner.__exit__(None, None, None)

    def humaneval(self, name):
        return self.runner.run_humaneval(fixture(name), PROBLEM)

    def test_humaneval_fixture_programs(self):
        self.assertEqual(self.humaneval("good_solution.py")[0], "pass")
        self.assertEqual(self.humaneval("wrong_solution.py")[0], "tests_failed")
        outcome, cause, _ = self.humaneval("syntax_error.py")
        self.assertEqual((outcome, cause), ("refused", "unsupported syntax"))
        outcome, cause, _ = self.humaneval("unsupported_del.py")
        self.assertEqual((outcome, cause), ("refused", "unsupported syntax"))
        outcome, cause, _ = self.humaneval("missing_module.py")
        self.assertEqual((outcome, cause), ("refused", "missing stdlib module"))
        outcome, cause, _ = self.humaneval("missing_builtin.py")
        self.assertEqual((outcome, cause), ("refused", "missing builtin"))
        outcome, cause, detail = self.humaneval("other_runtime.py")
        self.assertEqual((outcome, cause), ("refused", "other runtime error"))
        self.assertIn("re.sub", detail)

    def test_program_runner_io_fixtures(self):
        outcome, cause, _ = self.runner.run_program(fixture("io_open.py"))
        self.assertEqual((outcome, cause), ("refused", "I/O"))
        outcome, cause, _ = self.runner.run_program(fixture("io_argv.py"))
        self.assertEqual(outcome, "refused")
        self.assertEqual(cause, "other runtime error")
        self.assertEqual(self.runner.run_program(fixture("good_solution.py"))[0], "pass")


if __name__ == "__main__":
    unittest.main()
