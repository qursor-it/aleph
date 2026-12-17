#!/usr/bin/env python3
"""Offline tests for the EXP-002 harness. A fake model only; no network."""
import contextlib
import hashlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import harness

ROOT = pathlib.Path(__file__).resolve().parents[3]
SAMPLES = ROOT / "experiments" / "tasks" / "EXP-002-samples"
HARNESS = pathlib.Path(__file__).resolve().parent / "harness.py"

PRICES = {"default": {"input": 1.0, "cached_input": 0.5, "output": 2.0}}
USAGE = {"input": 1000, "cached_input": 100, "output": 50, "reasoning": 10}


def block(code, language=""):
    return f"```{language}\n{code.rstrip()}\n```"


def write_json(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def events(path, kind):
    return [record for record in harness.read_records(path) if record.get("event") == kind]


def hello_task(root):
    folder = pathlib.Path(root) / "hello"
    folder.mkdir()
    task = {"id": "hello", "category": "text", "statement": "Print hello.",
            "bash_natural": False, "files": {"read": [], "write": []}, "time_limit_s": 10}
    (folder / "task.json").write_text(json.dumps(task), encoding="utf-8")
    tests = [{"name": "one", "args": [], "stdout": "hello\n", "exit_code": 0}]
    (folder / "tests.json").write_text(json.dumps(tests), encoding="utf-8")
    return folder


class HarnessTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.temp.name)
        self.prices = write_json(self.dir / "prices.json", PRICES)
        self.log = self.dir / "log.jsonl"

    def tearDown(self):
        self.temp.cleanup()

    def answers(self, name, entries):
        return write_json(self.dir / name, entries)

    def test_python_passes_in_round_one(self):
        task = SAMPLES / "algorithm-primes"
        solution = (task / "ref" / "solution.py").read_text(encoding="utf-8")
        answers = self.answers("answers.json", [
            {"text": block(solution, "python"), "usage": USAGE},
        ])
        code = harness.main([
            "run", "--task", str(task), "--condition", "python",
            "--model", f"fake:{answers}", "--cap-eur", "1.0",
            "--prices", str(self.prices), "--out", str(self.log),
            "--rounds", "3", "--seed", "7",
        ])
        self.assertEqual(code, 0)

        rounds = events(self.log, "round")
        self.assertEqual(len(rounds), 1)
        record = rounds[0]
        self.assertTrue(record["passed"])
        self.assertTrue(record["check_ok"])
        self.assertEqual(record["tests_passed"], 4)
        self.assertEqual(record["tests_total"], 4)
        self.assertEqual(record["seed"], 7)
        self.assertEqual(record["usage"],
                         {"new_input": 900, "cached_input": 100, "output": 50, "reasoning": 10})

        summary = events(self.log, "summary")[0]
        self.assertTrue(summary["passed"])
        self.assertEqual(summary["rounds_to_pass"], 1)
        self.assertEqual(summary["total_tokens"]["new_input"], 900)
        self.assertAlmostEqual(summary["total_cost_eur"], 0.00107, places=9)

    def test_run_suite_covers_tasks_times_reps_and_resumes(self):
        names = ["algorithm-primes", "data-csv-column-sum"]
        refs = [(SAMPLES / n / "ref" / "solution.py").read_text(encoding="utf-8") for n in names]
        answers = self.answers("answers.json", [block(r, "python") for r in refs * 2])
        argv = ["run-suite", "--suite", str(SAMPLES), "--condition", "python",
                "--model", f"fake:{answers}", "--cap-eur", "1.0", "--prices", str(self.prices),
                "--out", str(self.log), "--reps", "2", "--limit", "2"]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(harness.main(argv), 0)
            self.assertEqual(harness.main(argv), 0)  # resumed: nothing left, no extra fake answer used
        done = [(r["task"], r["seed"], r["passed"]) for r in events(self.log, "summary")]
        self.assertEqual(done, [(names[0], 1, True), (names[1], 1, True),
                                (names[0], 2, True), (names[1], 2, True)])

    def test_opencode_chat_sends_system_first_then_only_new_turns(self):
        sent = []

        class Chat:
            def start(self):
                sent.append("START")

            def send(self, message):
                sent.append(message)
                return "ok", {"input": 10, "cache_read": 5, "cache_write": 1, "output": 3, "reasoning": 2}

        backend = harness.OpencodeChatBackend.__new__(harness.OpencodeChatBackend)
        import humaneval_ab
        backend.ab, backend.chat = humaneval_ab, Chat()
        answer = backend.complete([{"role": "system", "content": "SYS"}, {"role": "user", "content": "U1"}])
        backend.complete([{"role": "system", "content": "SYS"}, {"role": "user", "content": "U1"},
                          {"role": "assistant", "content": "ok"}, {"role": "user", "content": "FB"}])
        self.assertEqual(sent, ["START", "SYS\n\nU1", "FB"])
        self.assertEqual(harness.normalize_usage(answer["usage"]),
                         {"new_input": 11, "cached_input": 5, "output": 3, "reasoning": 2,
                          "cache_write": 1})

    def test_fails_then_passes_with_feedback(self):
        task = SAMPLES / "algorithm-primes"
        wrong = "import sys\nprint('wrong')\n"
        correct = (task / "ref" / "solution.py").read_text(encoding="utf-8")
        answers = self.answers("answers.json", [
            {"text": block(wrong, "python"), "usage": USAGE},
            {"text": block(correct, "python"), "usage": USAGE},
        ])
        backend = harness.FakeBackend(str(answers))
        harness.run_task(
            task, "python", backend, f"fake:{answers}", 1.0, PRICES, self.log,
            rounds=3, seed=11,
        )

        self.assertEqual(backend.index, 2)
        rounds = events(self.log, "round")
        self.assertFalse(rounds[0]["passed"])
        self.assertLess(rounds[0]["tests_passed"], rounds[0]["tests_total"])
        self.assertTrue(rounds[1]["passed"])

        feedback = backend.calls[1]["messages"][-1]["content"]
        self.assertIn("primes-below-ten", feedback)
        self.assertIn("expected stdout", feedback)
        self.assertEqual(events(self.log, "summary")[0]["rounds_to_pass"], 2)

    def test_missing_cap_exits_two(self):
        result = subprocess.run(
            [sys.executable, str(HARNESS), "run",
             "--task", str(SAMPLES / "algorithm-primes"),
             "--condition", "python", "--model", "fake:x.json",
             "--prices", str(self.prices), "--out", str(self.log)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--cap-eur", result.stderr)

    def test_second_runner_on_the_same_log_stops_before_any_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp, "log.jsonl")
            held = harness.lock_output(out)
            try:
                common = ["--model", "fake:unused.json", "--prices", str(self.prices),
                          "--out", str(out), "--cap-eur", "1.0"]
                run_proc = subprocess.run(
                    [sys.executable, str(HARNESS), "run",
                     "--task", str(SAMPLES / "algorithm-primes"),
                     "--condition", "python"] + common,
                    capture_output=True, text=True, timeout=120)
                suite_proc = subprocess.run(
                    [sys.executable, str(HARNESS), "run-suite",
                     "--suite", str(SAMPLES), "--condition", "python", "--limit", "1"] + common,
                    capture_output=True, text=True, timeout=120)
            finally:
                harness.unlock_output(held)
            for proc in (run_proc, suite_proc):
                self.assertEqual(proc.returncode, 1, proc.stderr)
                self.assertIn("another runner holds", proc.stderr)
                self.assertIn("log.jsonl.lock", proc.stderr)
            self.assertFalse(out.exists())

    def test_lock_is_released_when_run_and_run_suite_end(self):
        task = SAMPLES / "algorithm-primes"
        solution = (task / "ref" / "solution.py").read_text(encoding="utf-8")
        answers = self.answers("answers.json",
                               [{"text": block(solution), "usage": USAGE}] * 2)
        code = harness.main([
            "run", "--task", str(task), "--condition", "python",
            "--model", f"fake:{answers}", "--cap-eur", "1.0",
            "--prices", str(self.prices), "--out", str(self.log), "--rounds", "1",
        ])
        self.assertEqual(code, 0)
        held = harness.lock_output(self.log)
        harness.unlock_output(held)

        suite_log = self.dir / "suite.jsonl"
        with contextlib.redirect_stdout(io.StringIO()):
            code = harness.main([
                "run-suite", "--suite", str(SAMPLES), "--condition", "python",
                "--model", f"fake:{answers}", "--cap-eur", "1.0",
                "--prices", str(self.prices), "--out", str(suite_log),
                "--reps", "1", "--limit", "1",
            ])
        self.assertEqual(code, 0)
        held = harness.lock_output(suite_log)
        harness.unlock_output(held)

    def test_cap_counts_earlier_records_and_stops_before_the_call(self):
        task = SAMPLES / "algorithm-primes"
        solution = (task / "ref" / "solution.py").read_text(encoding="utf-8")
        first = self.answers("first.json", [{"text": block(solution), "usage": USAGE}])
        harness.run_task(task, "python", harness.FakeBackend(str(first)),
                         f"fake:{first}", 1.0, PRICES, self.log, rounds=1)
        spent = harness.previous_spend(self.log)
        self.assertGreater(spent, 0)

        second_answers = self.answers("second.json", [{"text": block(solution), "usage": USAGE}])
        second = harness.FakeBackend(str(second_answers))
        records = harness.run_task(task, "python", second, f"fake:{second_answers}",
                                   spent + 1e-9, PRICES, self.log, rounds=1)

        self.assertEqual(second.calls, [])
        self.assertFalse([record for record in records if record["event"] == "round"])
        stopped = [record for record in records if record["event"] == "stopped"]
        self.assertEqual(len(stopped), 1)
        self.assertEqual(stopped[0]["reason"], "cap")
        self.assertEqual(stopped[0]["message"], "stopped: cap")
        self.assertAlmostEqual(stopped[0]["spend_eur"], spent, places=9)
        self.assertFalse(events(self.log, "summary")[-1]["passed"])

    def test_provenance_in_round_and_summary(self):
        task = SAMPLES / "algorithm-primes"
        card = self.dir / "card.txt"
        card.write_text("Aleph is a programming language\n", encoding="utf-8")
        card_sha = hashlib.sha256(card.read_bytes()).hexdigest()
        fake_aleph = self.dir / "aleph"
        fake_aleph.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        fake_aleph.chmod(0o755)
        aleph_sha = hashlib.sha256(fake_aleph.read_bytes()).hexdigest()

        py_answers = self.answers("py.json", [{"text": block("print('x')", "python"),
                                              "usage": USAGE}])
        py_records = harness.run_task(
            task, "python", harness.FakeBackend(str(py_answers)), f"fake:{py_answers}",
            1.0, PRICES, self.log, rounds=1)
        for kind in ("round", "summary"):
            record = [r for r in py_records if r["event"] == kind][0]
            self.assertRegex(record["commit"], r"^[0-9a-f]{40}$")
            self.assertIsInstance(record["dirty"], bool)
            self.assertIsNone(record["llms_sha256"])
            self.assertIsNone(record["aleph_sha256"])
            self.assertIsNone(record["aleph_profile"])
            self.assertIsNone(record["prompt_extra_sha256"])

        aph_answers = self.answers("aph.json", [{"text": block("fn main() {}"), "usage": USAGE}])
        aph_records = harness.run_task(
            task, "aleph-llms", harness.FakeBackend(str(aph_answers)), f"fake:{aph_answers}",
            1.0, PRICES, self.log, rounds=1, llms_path=str(card), aleph=str(fake_aleph))
        for kind in ("round", "summary"):
            record = [r for r in aph_records if r["event"] == kind][0]
            self.assertRegex(record["commit"], r"^[0-9a-f]{40}$")
            self.assertIsInstance(record["dirty"], bool)
            self.assertEqual(record["llms_sha256"], card_sha)
            self.assertEqual(record["aleph_sha256"], aleph_sha)
            self.assertEqual(record["aleph_profile"], "unknown")
            self.assertIsNone(record["prompt_extra_sha256"])

        spent = harness.previous_spend(self.log)
        stopped_records = harness.run_task(
            task, "aleph-llms", harness.FakeBackend(str(aph_answers)), f"fake:{aph_answers}",
            spent + 1e-9, PRICES, self.log, rounds=1, llms_path=str(card),
            aleph=str(fake_aleph))
        stopped = [r for r in stopped_records if r["event"] == "stopped"][0]
        self.assertRegex(stopped["commit"], r"^[0-9a-f]{40}$")
        self.assertIsInstance(stopped["dirty"], bool)
        self.assertEqual(stopped["llms_sha256"], card_sha)
        self.assertEqual(stopped["aleph_sha256"], aleph_sha)
        self.assertEqual(stopped["aleph_profile"], "unknown")
        self.assertIsNone(stopped["prompt_extra_sha256"])

    def test_prompt_extra_dir_appends_to_the_task_prompt_and_records_hash(self):
        task = SAMPLES / "algorithm-primes"
        task_id = json.loads((task / "task.json").read_text(encoding="utf-8"))["id"]
        extra_dir = self.dir / "extra"
        extra_dir.mkdir()
        pseudocode = "1. Read the number.\n2. Print the answer.\n"
        extra_file = extra_dir / f"{task_id}.md"
        extra_file.write_text(pseudocode, encoding="utf-8")
        extra_sha = hashlib.sha256(extra_file.read_bytes()).hexdigest()

        system, user = harness.build_prompt(
            "aleph-llms", task, llms_path=ROOT / "llms.txt",
            prompt_extra_dir=str(extra_dir))
        self.assertIn("Pseudocode (algorithm outline):", user)
        self.assertTrue(user.rstrip("\n").endswith(pseudocode.rstrip("\n")))
        self.assertIn("Task:", user)
        self.assertNotIn(pseudocode, system)
        self.assertLess(user.index("Write the program in Aleph"), user.index(pseudocode))

        solution = (task / "ref" / "solution.py").read_text(encoding="utf-8")
        answers = self.answers("extra.json", [{"text": block(solution), "usage": USAGE}])
        backend = harness.FakeBackend(str(answers))
        records = harness.run_task(
            task, "python", backend, f"fake:{answers}", 1.0, PRICES, self.log,
            rounds=1, prompt_extra_dir=str(extra_dir))
        self.assertIn(pseudocode.rstrip("\n"), backend.calls[0]["messages"][1]["content"])
        for kind in ("round", "summary"):
            record = [r for r in records if r["event"] == kind][0]
            self.assertEqual(record["prompt_extra_sha256"], extra_sha)

    def test_missing_prompt_extra_file_stops_before_the_first_call(self):
        task = SAMPLES / "algorithm-primes"
        extra_dir = self.dir / "extra"
        extra_dir.mkdir()
        answers = self.answers("missing-extra.json", [{"text": block("print('x')"),
                                                       "usage": USAGE}])
        backend = harness.FakeBackend(str(answers))
        with self.assertRaises(SystemExit) as caught:
            harness.run_task(task, "python", backend, f"fake:{answers}", 1.0,
                             PRICES, self.log, rounds=1,
                             prompt_extra_dir=str(extra_dir))
        self.assertIn("prompt extra file not found", str(caught.exception))
        self.assertEqual(backend.calls, [])
        self.assertFalse(self.log.exists())

    def test_run_suite_prompt_extra_dir_and_only(self):
        solution = (SAMPLES / "algorithm-primes" / "ref" / "solution.py").read_text(encoding="utf-8")
        extra_dir = self.dir / "extra"
        extra_dir.mkdir()
        extra_file = extra_dir / "algorithm-primes.md"
        extra_file.write_text("1. Do the prime thing.\n", encoding="utf-8")
        extra_sha = hashlib.sha256(extra_file.read_bytes()).hexdigest()
        answers = self.answers("suite-extra.json", [{"text": block(solution, "python"),
                                                     "usage": USAGE}])
        argv = ["run-suite", "--suite", str(SAMPLES), "--condition", "python",
                "--model", f"fake:{answers}", "--cap-eur", "1.0",
                "--prices", str(self.prices), "--out", str(self.log),
                "--reps", "1", "--limit", "2",
                "--only", "algorithm-primes",
                "--prompt-extra-dir", str(extra_dir)]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(harness.main(argv), 0)
        summaries = events(self.log, "summary")
        self.assertEqual([record["task"] for record in summaries], ["algorithm-primes"])
        self.assertTrue(summaries[0]["passed"])
        self.assertEqual(summaries[0]["prompt_extra_sha256"], extra_sha)
        rounds = events(self.log, "round")
        self.assertEqual(rounds[0]["prompt_extra_sha256"], extra_sha)

    def test_run_suite_only_rejects_unknown_task(self):
        answers = self.answers("unused.json", [])
        with self.assertRaises(SystemExit) as caught:
            with contextlib.redirect_stdout(io.StringIO()):
                harness.main([
                    "run-suite", "--suite", str(SAMPLES), "--condition", "python",
                    "--model", f"fake:{answers}", "--cap-eur", "1.0",
                    "--prices", str(self.prices), "--out", str(self.log),
                    "--reps", "1", "--only", "no-such-task"])
        self.assertIn("unknown task(s) for --only: no-such-task", str(caught.exception))
        self.assertFalse(self.log.exists())

    def test_aleph_prompt_has_llms_and_examples_exclude_current_task(self):
        task = SAMPLES / "algorithm-primes"
        system, user = harness.build_prompt(
            "aleph-llms-examples", task,
            llms_path=ROOT / "llms.txt", examples_dir=SAMPLES)
        self.assertIn("Aleph is a programming language", system)
        self.assertIn("## 5. Expressions", system)

        examples = harness.load_examples(SAMPLES, task)
        ids = [example["id"] for example in examples]
        self.assertLessEqual(len(examples), 5)
        self.assertNotIn("algorithm-primes", ids)
        self.assertIn("### Example", user)
        self.assertIn("data-csv-column-sum", user)
        self.assertNotIn("### Example algorithm-primes", user)
        current_solution = (task / "ref" / "solution.aph").read_text(encoding="utf-8").strip()
        self.assertNotIn(current_solution, user)

        aleph_system, _ = harness.build_prompt("aleph-llms", task, llms_path=ROOT / "llms.txt")
        self.assertIn("## 9. Diagnostics", aleph_system)

    def test_summary_numbers_by_condition(self):
        prime = (SAMPLES / "algorithm-primes" / "ref" / "solution.py").read_text(encoding="utf-8")
        top = (SAMPLES / "text-top-words" / "ref" / "solution.py").read_text(encoding="utf-8")
        wrong = "print('wrong')\n"
        entry = lambda text: {"text": block(text), "usage": USAGE}

        runs = [
            ("algorithm-primes", [entry(prime)]),
            ("text-top-words", [entry(wrong), entry(top)]),
            ("json-field", [entry(wrong), entry(wrong)]),
        ]
        for index, (name, answers_list) in enumerate(runs):
            answers = self.answers(f"answers-{index}.json", answers_list)
            harness.run_task(SAMPLES / name, "python", harness.FakeBackend(str(answers)),
                             f"fake:{answers}", 1.0, PRICES, self.log, rounds=2)

        summary = harness.summarize(self.log)
        stats = summary["by_condition"]["python"]
        self.assertEqual(summary["runs"], 3)
        self.assertEqual(stats["runs"], 3)
        self.assertEqual(stats["solved"], 2)
        self.assertAlmostEqual(stats["pass_at_1"], 1 / 3)
        self.assertAlmostEqual(stats["pass_at_k"], 2 / 3)
        self.assertEqual(stats["k"], 2)
        self.assertAlmostEqual(stats["mean_rounds_to_pass"], 1.5)
        self.assertAlmostEqual(stats["tokens_per_solved"]["new_input"], 1350)
        self.assertAlmostEqual(stats["tokens_per_solved"]["cached_input"], 150)
        self.assertAlmostEqual(stats["tokens_per_solved"]["output"], 75)
        self.assertAlmostEqual(stats["tokens_per_solved"]["reasoning"], 15)
        self.assertAlmostEqual(stats["cost_eur_per_solved"], 0.001605, places=9)
        self.assertAlmostEqual(stats["total_cost_eur"], 0.00535, places=9)

        result = subprocess.run([sys.executable, str(HARNESS), "summary", str(self.log)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["runs"], 3)

    def test_aleph_condition_with_binary(self):
        aleph = harness.resolve_aleph()
        if not (pathlib.Path(aleph).is_file() or shutil.which(aleph)):
            self.skipTest(f"Aleph binary not found: {aleph}")
        task = SAMPLES / "algorithm-primes"
        solution = (task / "ref" / "solution.aph").read_text(encoding="utf-8")
        answers = self.answers("aleph-answers.json", [{"text": block(solution, "aleph"),
                                                      "usage": USAGE}])
        records = harness.run_task(
            task, "aleph-llms", harness.FakeBackend(str(answers)), f"fake:{answers}",
            1.0, PRICES, self.log, rounds=1, aleph=aleph)
        rounds = [record for record in records if record["event"] == "round"]
        self.assertEqual(len(rounds), 1)
        self.assertTrue(rounds[0]["check_ok"], rounds[0])
        self.assertTrue(rounds[0]["passed"], rounds[0])

    def test_relative_aleph_is_resolved_to_an_absolute_path(self):
        binary = self.dir / "bin" / "aleph"
        binary.parent.mkdir()
        binary.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        binary.chmod(0o755)
        previous = os.getcwd()
        os.chdir(self.dir)
        try:
            with mock.patch.dict(os.environ, {"ALEPH": "bin/aleph"}):
                resolved = harness.resolve_aleph()
        finally:
            os.chdir(previous)
        self.assertEqual(resolved, str(binary.resolve()))

    def test_aleph_run_passes_hidden_tests_with_a_relative_ALEPH(self):
        task = hello_task(self.dir)
        binary = self.dir / "bin" / "aleph"
        binary.parent.mkdir()
        binary.write_text("#!/bin/sh\necho hello\n", encoding="utf-8")
        binary.chmod(0o755)
        answers = self.answers("relative.json", [{"text": block("fn main() {}"),
                                                 "usage": USAGE}])
        previous = os.getcwd()
        os.chdir(self.dir)
        try:
            with mock.patch.dict(os.environ, {"ALEPH": "bin/aleph"}):
                records = harness.run_task(
                    task, "aleph-llms", harness.FakeBackend(str(answers)),
                    f"fake:{answers}", 1.0, PRICES, self.log, rounds=1)
        finally:
            os.chdir(previous)
        rounds = [record for record in records if record["event"] == "round"]
        self.assertEqual(len(rounds), 1)
        self.assertTrue(rounds[0]["check_ok"], rounds[0])
        self.assertTrue(rounds[0]["passed"], rounds[0])

    def test_aleph_run_stops_before_the_first_call_without_an_executable(self):
        task = hello_task(self.dir)
        answers = self.answers("missing.json", [{"text": block("fn main() {}"),
                                                "usage": USAGE}])
        with self.assertRaises(SystemExit) as caught:
            harness.run_task(
                task, "aleph-llms", harness.FakeBackend(str(answers)),
                f"fake:{answers}", 1.0, PRICES, self.log, rounds=1,
                aleph=str(self.dir / "missing-aleph"))
        self.assertIn("not an executable file", str(caught.exception))
        self.assertFalse(self.log.exists())

    def test_debug_aleph_is_refused_before_the_first_call(self):
        task = hello_task(self.dir)
        binary = self.dir / "target" / "debug" / "aleph"
        binary.parent.mkdir(parents=True)
        binary.write_text("#!/bin/sh\necho hello\n", encoding="utf-8")
        binary.chmod(0o755)
        answers = self.answers("debug.json", [{"text": block("fn main() {}"),
                                               "usage": USAGE}])
        backend = harness.FakeBackend(str(answers))
        with self.assertRaises(SystemExit) as caught:
            harness.run_task(
                task, "aleph-llms", backend, f"fake:{answers}",
                1.0, PRICES, self.log, rounds=1, aleph=str(binary))
        self.assertIn("debug build", str(caught.exception))
        self.assertIn("release", str(caught.exception))
        self.assertEqual(backend.calls, [])
        self.assertFalse(self.log.exists())

    def test_release_aleph_profile_is_recorded_in_provenance(self):
        task = hello_task(self.dir)
        binary = self.dir / "target" / "release" / "aleph"
        binary.parent.mkdir(parents=True)
        binary.write_text("#!/bin/sh\necho hello\n", encoding="utf-8")
        binary.chmod(0o755)
        answers = self.answers("release.json", [{"text": block("fn main() {}"),
                                                 "usage": USAGE}])
        records = harness.run_task(
            task, "aleph-llms", harness.FakeBackend(str(answers)), f"fake:{answers}",
            1.0, PRICES, self.log, rounds=1, aleph=str(binary))
        for kind in ("round", "summary"):
            record = [r for r in records if r["event"] == kind][0]
            self.assertEqual(record["aleph_profile"], "release")

    def test_extract_code_block_unclosed_drops_opening_fence_line(self):
        text = "```aleph\nfn main -> i64\n 1"
        self.assertEqual(harness.extract_code_block(text), "fn main -> i64\n 1")

    def test_extract_code_block_unclosed_bare_fence(self):
        text = "```\nfn main -> i64\n 1\n"
        self.assertEqual(harness.extract_code_block(text), "fn main -> i64\n 1")

    def test_extract_code_block_closed_still_returns_last_block(self):
        text = "```aleph\nold\n```\nprose\n```aleph\nnew\n```\n"
        self.assertEqual(harness.extract_code_block(text), "new")

    def test_extract_code_block_without_fence_returns_whole_answer(self):
        text = "  fn main -> i64\n 1\n"
        self.assertEqual(harness.extract_code_block(text), "fn main -> i64\n 1")

    def test_strip_unclosed_fence_drops_trailing_unmatched_fence(self):
        text = "```aleph\nfn main -> i64\n 1\n```"
        self.assertEqual(harness.strip_unclosed_fence(text), "fn main -> i64\n 1")

    def test_openai_usage_does_not_count_reasoning_as_output(self):
        payload = {
            "choices": [{"message": {"content": "ok"}}],
            "usage": {
                "prompt_tokens": 20,
                "completion_tokens": 100,
                "completion_tokens_details": {"reasoning_tokens": 60},
            },
        }

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps(payload).encode("utf-8")

        backend = harness.OpenAIBackend("test-model")
        env = {"OPENAI_BASE_URL": "http://example.invalid/v1",
               "OPENAI_API_KEY": "test-key"}
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(harness.urllib.request, "urlopen",
                                  return_value=Response()):
            answer = backend.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(answer["usage"]["output"], 40)
        self.assertEqual(answer["usage"]["reasoning"], 60)
        self.assertEqual(answer["usage"]["input"], 20)

    def test_openai_usage_floors_output_when_reasoning_exceeds_completion(self):
        payload = {
            "choices": [{"message": {"content": "ok"}}],
            "usage": {
                "prompt_tokens": 20,
                "completion_tokens": 30,
                "completion_tokens_details": {"reasoning_tokens": 40},
            },
        }

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps(payload).encode("utf-8")

        backend = harness.OpenAIBackend("test-model")
        env = {"OPENAI_BASE_URL": "http://example.invalid/v1",
               "OPENAI_API_KEY": "test-key"}
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(harness.urllib.request, "urlopen",
                                  return_value=Response()):
            answer = backend.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(answer["usage"]["output"], 0)
        self.assertEqual(answer["usage"]["reasoning"], 40)


class ClaudeSuiteBackendTest(unittest.TestCase):
    def test_make_backend_claude_uses_claude_cli_backend(self):
        backend = harness.make_backend("claude:claude-haiku-5-5")
        self.assertEqual(type(backend.chat).__name__, "ClaudeBackend")
        self.assertEqual(backend.chat.model, "claude-haiku-5-5")

    def test_normalize_usage_keeps_cache_write_and_list_cost_only_when_reported(self):
        plain = harness.normalize_usage({"input": 10, "cached_input": 4, "output": 3, "reasoning": 2})
        self.assertEqual(set(plain), {"new_input", "cached_input", "output", "reasoning"})
        full = harness.normalize_usage({"input": 10, "cached_input": 4, "output": 3, "reasoning": 2,
                                        "cache_write": 5, "list_cost_usd": 0.25})
        self.assertEqual(full["new_input"], 6)
        self.assertEqual(full["cache_write"], 5)
        self.assertEqual(full["list_cost_usd"], 0.25)


if __name__ == "__main__":
    unittest.main()
