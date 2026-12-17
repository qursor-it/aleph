#!/usr/bin/env python3
"""Offline tests for humaneval_ab.py: fake model only, no network."""
import argparse
import contextlib
import gzip
import hashlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import humaneval_ab as h

BODY = " let s sort numbers\n > len filter lam i < - nth s + i 1 nth s i threshold range 0 - len s 1 0\n"


def block(code, lang):
    return f"```{lang}\n{code}```"


class AlephPathTest(unittest.TestCase):
    def test_relative_aleph_is_resolved_to_an_absolute_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            binary = root / "bin" / "aleph"
            binary.parent.mkdir()
            binary.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
            binary.chmod(0o755)
            expected = str(binary.resolve())
            previous = os.getcwd()
            os.chdir(root)
            try:
                with mock.patch.dict(os.environ, {"ALEPH": "bin/aleph"}):
                    resolved = h.resolve_aleph()
            finally:
                os.chdir(previous)
        self.assertEqual(resolved, expected)

    def test_relative_aleph_passes_visible_check_from_a_temp_cwd(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            binary = root / "bin" / "aleph"
            binary.parent.mkdir()
            binary.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            binary.chmod(0o755)
            previous = os.getcwd()
            saved = (h.ALEPH_BIN, h.evaluate.ALEPH)
            os.chdir(root)
            try:
                h.ALEPH_BIN = "bin/aleph"
                ok, out = h.visible_check("aleph", "fn main() {}\n", None)
            finally:
                os.chdir(previous)
                h.ALEPH_BIN, h.evaluate.ALEPH = saved
        self.assertTrue(ok, out)

    def test_run_stops_before_the_first_call_without_an_executable(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp, "log.jsonl")
            calls = []
            saved = (h.make_backend, h.ALEPH_BIN)
            h.ALEPH_BIN = str(pathlib.Path(tmp) / "missing-aleph")
            h.make_backend = lambda spec, wd: calls.append(("backend", spec))
            try:
                with self.assertRaises(SystemExit) as caught:
                    h.cmd_run(argparse.Namespace(out=str(out), llms=None, model="fake:x", lang="aleph",
                                                 rep=1, rounds=1, only=None, limit=None, overhead=0))
            finally:
                h.make_backend, h.ALEPH_BIN = saved
            self.assertIn("not an executable file", str(caught.exception))
            self.assertFalse(out.exists())
            self.assertEqual(calls, [])


class CodeBlockTest(unittest.TestCase):
    def test_unclosed_aleph_fence_drops_opening_line(self):
        text = "```aleph\nfn main() {}\n"
        self.assertEqual(h.code_block(text, "aleph"), "fn main() {}")

    def test_closed_bare_fence_returns_body(self):
        text = "```\nfn main() {}\n```"
        self.assertEqual(h.code_block(text, "aleph"), "fn main() {}\n")

    def test_closed_block_prefers_matching_language(self):
        text = "```python\npass\n```\n```aleph\nfn main() {}\n```"
        self.assertEqual(h.code_block(text, "aleph"), "fn main() {}\n")

    def test_no_fence_returns_whole_answer(self):
        text = "fn main() {}\n"
        self.assertEqual(h.code_block(text, "aleph"), "fn main() {}")


class SurfaceABTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not pathlib.Path(h.ALEPH_BIN).is_file():
            raise unittest.SkipTest("aleph binary not found; set ALEPH")
        cls.prob = h.problems()[0]
        cls.prefix_good = cls.prob["aleph"]["prompt"] + BODY
        cls.surface_good = h.to_surface_code(cls.prefix_good)

    def test_prompt_is_the_surface_form_and_default_card_is_surface(self):
        prompt = h.surface_prompt(self.prob)
        self.assertIn("ex hascloseelements([1.0, 2.0, 3.0], 0.5) = false", prompt)
        self.assertNotIn("ex hascloseelements [", prompt)
        with tempfile.TemporaryDirectory() as tmp:
            answers = pathlib.Path(tmp, "a.json")
            answers.write_text(json.dumps([block(self.surface_good, "aleph")]))
            backend = h.FakeBackend(str(answers))
            h.session(backend, "surface", self.prob, 1)
        self.assertIn("(surface syntax)", backend.messages[0])

    def test_correct_surface_answer_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            answers = pathlib.Path(tmp, "a.json")
            answers.write_text(json.dumps([block(self.surface_good, "aleph")]))
            backend = h.FakeBackend(str(answers))
            rounds = h.session(backend, "surface", self.prob, 1)
        self.assertTrue(rounds[0]["visible_ok"])
        self.assertEqual(rounds[0]["hidden"], "pass")
        self.assertIn("prefix", rounds[0])
        self.assertIn("filter", rounds[0]["prefix"])
        self.assertIn("hascloseelements([", backend.messages[0])

    def test_surface_syntax_error_feeds_back_and_scores_no_compile(self):
        bad = "fn hascloseelements numbers:list f64 threshold:f64 -> bool\n 1 +\n"
        with tempfile.TemporaryDirectory() as tmp:
            answers = pathlib.Path(tmp, "a.json")
            answers.write_text(json.dumps([block(bad, "aleph"),
                                           block(self.surface_good, "aleph")]))
            backend = h.FakeBackend(str(answers))
            rounds = h.session(backend, "surface", self.prob, 2)
        self.assertEqual([r["hidden"] for r in rounds], ["no-compile", "pass"])
        self.assertFalse(rounds[0]["visible_ok"])
        self.assertIsNone(rounds[0]["prefix"])
        self.assertIn("surface syntax", rounds[0]["check"])
        self.assertIn("surface syntax", backend.messages[1])


class HumanEvalABTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prob = h.problems()[0]
        canon = next(map(json.loads, gzip.open(h.HE / "python" / "HumanEval.jsonl.gz", "rt")))
        cls.py_good = cls.prob["python"]["prompt"] + canon["canonical_solution"]
        cls.al_good = cls.prob["aleph"]["prompt"] + BODY

    def test_problem_set_pairs_every_aleph_problem_with_python(self):
        probs = h.problems()
        self.assertEqual(len(probs), 156)
        self.assertTrue(all(p["aleph"]["original"] == p["python"]["task_id"] for p in probs))

    def test_checks_and_hidden_scores(self):
        self.assertEqual(h.visible_check("aleph", self.al_good, self.prob), (True, ""))
        self.assertEqual(h.hidden_score("aleph", self.al_good, self.prob), "pass")
        self.assertTrue(h.visible_check("python", self.py_good, self.prob)[0])
        self.assertEqual(h.hidden_score("python", self.py_good, self.prob), "pass")
        wrong_py = self.prob["python"]["prompt"] + "    return True\n"
        ok, out = h.visible_check("python", wrong_py, self.prob)
        self.assertFalse(ok)
        self.assertIn("example failed", out)
        self.assertEqual(h.hidden_score("python", wrong_py, self.prob), "wrong")
        self.assertEqual(h.hidden_score("aleph", "fn other -> i64\n 1\n", self.prob), "no-compile")
        self.assertEqual(h.hidden_score("python", "def (", self.prob), "no-compile")

    def test_round_loop_feeds_back_and_stops_at_visible_pass(self):
        wrong = self.prob["aleph"]["prompt"] + " true\n"
        with tempfile.TemporaryDirectory() as tmp:
            answers = pathlib.Path(tmp, "a.json")
            answers.write_text(json.dumps([block(wrong, "aleph"), block(self.al_good, "aleph"), "unused"]))
            backend = h.FakeBackend(str(answers))
            rounds = h.session(backend, "aleph", self.prob, 5)
        self.assertEqual([r["visible_ok"] for r in rounds], [False, True])
        self.assertEqual([r["hidden"] for r in rounds], ["wrong", "pass"])
        self.assertIn("E002", rounds[0]["check"])

    def test_bare_feedback_withholds_the_check_output(self):
        wrong = self.prob["aleph"]["prompt"] + " true\n"
        with tempfile.TemporaryDirectory() as tmp:
            answers = pathlib.Path(tmp, "a.json")
            answers.write_text(json.dumps([block(wrong, "aleph"), block(self.al_good, "aleph")]))
            backend = h.FakeBackend(str(answers))
            rounds = h.session(backend, "aleph", self.prob, 5, feedback="bare")
        self.assertIn("E002", rounds[0]["check"])  # still logged for analysis
        self.assertNotIn("E002", backend.messages[1])
        self.assertIn(h.BARE_OUTPUT, backend.messages[1])

    def test_send_once_collects_reasoning_text_from_events(self):
        events = [
            {"type": "reasoning", "part": {"text": "Let me think. "}},
            {"type": "reasoning", "part": {"text": "Now write it."}},
            {"type": "text", "part": {"text": block(self.al_good, "aleph")}},
            {"type": "step_finish", "part": {"tokens": {"input": 10, "output": 5, "reasoning": 7,
                                                        "cache": {"read": 2, "write": 3}}, "cost": 0.0}},
        ]
        calls = []

        def fake_run_cmd(args, cwd, timeout=20):
            calls.append(args)
            return 0, "\n".join(json.dumps(e) for e in events)

        run_cmd, h.run_cmd = h.run_cmd, fake_run_cmd
        try:
            with tempfile.TemporaryDirectory() as tmp:
                b = h.OpencodeBackend("opencode-go/deepseek-v4.1-flash", tmp)
                text, usage = b._send_once("hi")
        finally:
            h.run_cmd = run_cmd
        self.assertIn("--thinking", calls[0])
        self.assertEqual(usage["reasoning_text"], "Let me think. Now write it.")
        self.assertEqual(usage["reasoning"], 7)
        self.assertIn("fn", text)

    def test_session_records_reasoning_text_on_the_round(self):
        good = self.al_good

        class Backend:
            def start(self):
                pass

            def send(self, message):
                return block(good, "aleph"), {"reasoning_text": "why", "steps": 1}

        (round_,) = h.session(Backend(), "aleph", self.prob, 1)
        self.assertEqual(round_["reasoning_text"], "why")
        self.assertNotIn("reasoning_text", round_["usage"])

    def test_backend_failure_raises_and_keeps_the_prior_session(self):
        b = h.OpencodeBackend.__new__(h.OpencodeBackend)
        b.session = "good"
        calls = []

        def broken(message):
            calls.append(message)
            b.session = "broken"
            return "", {"error": "Unexpected server error"}
        b._send_once = broken
        sleep, h.time.sleep = h.time.sleep, lambda s: None
        try:
            with self.assertRaises(h.BackendError):
                b.send("hi")
        finally:
            h.time.sleep = sleep
        self.assertEqual((len(calls), b.session), (5, "good"))

    def test_empty_answer_is_retried_then_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            answers = pathlib.Path(tmp, "a.json")
            answers.write_text(json.dumps(["", block(self.al_good, "aleph")]))
            backend = h.FakeBackend(str(answers))
            sleep, h.time.sleep = h.time.sleep, lambda s: None
            try:
                rounds = h.session(backend, "aleph", self.prob, 1)
            finally:
                h.time.sleep = sleep
        self.assertEqual([r["hidden"] for r in rounds], ["pass"])
        self.assertNotIn("error", rounds[0])

    def test_never_answering_backend_records_a_failed_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            answers = pathlib.Path(tmp, "a.json")
            answers.write_text(json.dumps(["", "", "", "", ""]))
            backend = h.FakeBackend(str(answers))
            sleep, h.time.sleep = h.time.sleep, lambda s: None
            try:
                rounds = h.session(backend, "aleph", self.prob, 3)
            finally:
                h.time.sleep = sleep
        self.assertEqual(len(rounds), 1)
        self.assertEqual(rounds[0]["hidden"], "error")
        self.assertFalse(rounds[0]["visible_ok"])
        self.assertEqual(rounds[0]["code"], "")
        self.assertIn("error", rounds[0])
        self.assertEqual(len(backend.messages), 1 + len(h.EMPTY_WAITS))

    def test_run_records_an_empty_answer_instead_of_aborting(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp, "log.jsonl")

            class Backend:
                def start(self):
                    pass

                def send(self, message):
                    return "", {"steps": 1}

            saved = (h.make_backend, h.problems, h.git_head, h.time.sleep)
            h.make_backend = lambda spec, wd: Backend()
            h.problems = lambda: [self.prob]
            h.git_head = lambda: "deadbeef"
            h.time.sleep = lambda s: None
            try:
                args = argparse.Namespace(out=str(out), llms=None, model="fake:x", lang="aleph",
                                          rep=1, rounds=3, only=None, limit=None, overhead=0)
                h.cmd_run(args)
            finally:
                h.make_backend, h.problems, h.git_head, h.time.sleep = saved
            rec = json.loads(out.read_text(encoding="utf-8"))
        self.assertNotEqual(rec["first"], "pass")
        self.assertNotEqual(rec["final"], "pass")
        self.assertIn("error", rec)
        self.assertEqual(len(rec["rounds"]), 1)

    def test_result_metrics_gap_and_ratio(self):
        def rec(name, lang, first, tokens):
            return {"name": name, "lang": lang, "first": first, "final": "pass", "rounds": [
                {"usage": {"input": tokens, "output": 0, "steps": 1}, "wall_s": 1.0, "code": ""}]}
        recs = [rec("a", "python", "pass", 100), rec("a", "aleph", "wrong", 300),
                rec("b", "python", "pass", 100), rec("b", "aleph", "pass", 300)]
        m = {(x["name"], x.get("condition")): x for x in h.result_metrics(recs, overhead=0, resamples=50)}
        self.assertEqual(m[("pass@1 gap aleph-python", None)]["value"], -0.5)
        self.assertEqual(m[("tokens_per_solved ratio aleph/python", None)]["value"], 3.0)
        self.assertEqual(m[("tokens_per_solved ratio aleph/python", None)]["ci95"], [3.0, 3.0])

    def test_result_metrics_one_language_log(self):
        def rec(name, first, tokens):
            return {"name": name, "lang": "aleph", "first": first, "final": "pass", "rounds": [
                {"usage": {"input": tokens, "output": 0, "steps": 1}, "wall_s": 1.0, "code": ""}]}
        recs = [rec("a", "pass", 100), rec("b", "wrong", 300)]
        m = h.result_metrics(recs, overhead=0, resamples=10)
        by = {(x["name"], x.get("condition")): x for x in m}
        self.assertEqual(by[("pass@1", "aleph")]["value"], 0.5)
        self.assertEqual(by[("pass_final", "aleph")]["value"], 1.0)
        self.assertNotIn("python", {x.get("condition") for x in m})
        names = {x["name"] for x in m}
        self.assertNotIn("pass@1 gap aleph-python", names)
        self.assertNotIn("tokens_per_solved ratio aleph/python", names)

    def test_metrics_command_runs_on_a_one_language_log(self):
        rec = {"name": "p", "lang": "aleph", "first": "pass", "final": "pass", "overhead": 0,
               "rounds": [{"usage": {"input": 10, "output": 2, "steps": 1}, "wall_s": 1.0, "code": "x"}]}
        with tempfile.TemporaryDirectory() as tmp:
            log = pathlib.Path(tmp, "log.jsonl")
            log.write_text(json.dumps(rec) + "\n")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                h.main(["metrics", str(log)])
        rows = json.loads(buf.getvalue())
        self.assertIn(("pass@1", "aleph"), {(x["name"], x.get("condition")) for x in rows})

    def test_summary_counts_pass_rounds_and_net_tokens(self):
        rec = {"lang": "aleph", "first": "wrong", "final": "pass",
               "rounds": [{"usage": {"input": 6000, "output": 100, "steps": 1}, "code": "x"},
                          {"usage": {"input": 7000, "output": 50, "steps": 1}, "code": "xy"}]}
        (line,) = h.summarize([rec], overhead=5000)
        self.assertIn("pass@1 0.000 final 1.000 rounds 2.00 input-net 3000 output 150", line)

    def test_llms_option_sends_that_file_and_records_its_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            llms = pathlib.Path(tmp, "spec.txt")
            llms.write_text("CUSTOM-SPEC-MARKER\n", encoding="utf-8")
            out = pathlib.Path(tmp, "log.jsonl")
            sent = []

            class Backend:
                def start(self):
                    pass

                def send(self, message, answer=block(self.al_good, "aleph")):
                    sent.append(message)
                    return answer, {"steps": 1}

            saved = (h.make_backend, h.problems, h.git_head)
            h.make_backend = lambda spec, wd: Backend()
            h.problems = lambda: [self.prob]
            h.git_head = lambda: "deadbeef"
            try:
                args = argparse.Namespace(out=str(out), llms=str(llms), model="fake:x", lang="aleph",
                                          rep=1, rounds=1, only=None, limit=None, overhead=0)
                h.cmd_run(args)
            finally:
                h.make_backend, h.problems, h.git_head = saved
            rec = json.loads(out.read_text(encoding="utf-8"))
        self.assertIn("CUSTOM-SPEC-MARKER", sent[0])
        self.assertNotIn(h.LLMS.read_text(encoding="utf-8")[:40], sent[0])
        self.assertEqual(rec["llms_sha256"], hashlib.sha256(b"CUSTOM-SPEC-MARKER\n").hexdigest()[:16])

    def test_calibrate_returns_empty_call_input_tokens(self):
        class Backend:
            def start(self):
                pass

            def send(self, message):
                self.message = message
                return "4", {"input": 7000, "cache_read": 100, "cache_write": 50, "steps": 1}

        backend = Backend()
        self.assertEqual(h.calibrate(backend), 7150)
        self.assertEqual(backend.message, h.CALIBRATE_MESSAGE)

    def test_log_overhead_reads_records_and_defaults_to_zero(self):
        self.assertEqual(h.log_overhead([{"overhead": 7000}, {"overhead": 7000}]), 7000)
        self.assertEqual(h.log_overhead([{"name": "old record without calibration"}]), 0)
        self.assertEqual(h.log_overhead([]), 0)
        with self.assertRaises(SystemExit):
            h.log_overhead([{"overhead": 1}, {"overhead": 2}])

    def test_run_calibrates_and_records_the_overhead(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp, "log.jsonl")
            sent = []

            class Backend:
                def start(self):
                    pass

                def send(self, message, answer=block(self.al_good, "aleph")):
                    sent.append(message)
                    if message == h.CALIBRATE_MESSAGE:
                        return "4", {"input": 7000, "steps": 1}
                    return answer, {"input": 100, "output": 5, "steps": 1}

            saved = (h.make_backend, h.problems, h.git_head)
            h.make_backend = lambda spec, wd: Backend()
            h.problems = lambda: [self.prob]
            h.git_head = lambda: "deadbeef"
            try:
                args = argparse.Namespace(out=str(out), llms=None, model="fake:x", lang="aleph",
                                          rep=1, rounds=1, only=None, limit=None, overhead=None)
                h.cmd_run(args)
            finally:
                h.make_backend, h.problems, h.git_head = saved
            rec = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(sent[0], h.CALIBRATE_MESSAGE)
        self.assertEqual(rec["overhead"], 7000)

    def test_summary_and_metrics_use_the_log_overhead(self):
        def rec(lang):
            return {"name": "p", "lang": lang, "first": "pass", "final": "pass", "overhead": 7000,
                    "rounds": [{"usage": {"input": 7500, "output": 10, "steps": 1}, "wall_s": 1.0,
                                "code": "x"}]}
        with tempfile.TemporaryDirectory() as tmp:
            log = pathlib.Path(tmp, "log.jsonl")
            log.write_text("\n".join(json.dumps(rec(lang)) for lang in ("aleph", "python")) + "\n")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                h.main(["summary", str(log)])
            self.assertIn("input-net 500 output 10", buf.getvalue())
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                h.main(["metrics", str(log)])
            m = {(x["name"], x.get("condition")): x for x in json.loads(buf.getvalue())}
        self.assertEqual(m[("median net input tokens per session", "aleph")]["value"], 500)


    def test_batch_sends_the_card_once_per_conversation(self):
        import argparse
        probs = h.problems()[:3]
        with tempfile.TemporaryDirectory() as tmp:
            answers = pathlib.Path(tmp, "a.json")
            answers.write_text(json.dumps(["no code"] * 3))
            backend = h.FakeBackend(str(answers))
            make, h.make_backend = h.make_backend, lambda spec, wd: backend
            try:
                h.cmd_run(argparse.Namespace(model="fake:x", lang="aleph", out=str(pathlib.Path(tmp, "log.jsonl")),
                                             rep=1, rounds=1, only=",".join(p["name"] for p in probs), limit=None,
                                             llms=None, overhead=0, feedback="full", batch=2))
            finally:
                h.make_backend = make
            recs = [json.loads(l) for l in pathlib.Path(tmp, "log.jsonl").read_text().splitlines()]
        self.assertEqual(backend.starts, 2)
        self.assertIn("complete reference", backend.messages[0])
        self.assertTrue(backend.messages[1].startswith("Next problem"))
        self.assertNotIn("complete reference", backend.messages[1])
        self.assertIn("complete reference", backend.messages[2])
        self.assertEqual([(r["chunk"], r["position"], r["batch"]) for r in recs], [(0, 0, 2), (0, 1, 2), (1, 0, 2)])

    def _resume_with_old_records(self, old, names, answers):
        import argparse
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp, "log.jsonl")
            out.write_text("\n".join(json.dumps(r) for r in old) + "\n")
            answer_file = pathlib.Path(tmp, "a.json")
            answer_file.write_text(json.dumps(answers))
            backend = h.FakeBackend(str(answer_file))
            make, h.make_backend = h.make_backend, lambda spec, wd: backend
            try:
                h.cmd_run(argparse.Namespace(model="fake:x", lang="aleph", out=str(out),
                                             rep=1, rounds=1, only=",".join(names), limit=None,
                                             llms=None, overhead=0, feedback="full", batch=2))
            finally:
                h.make_backend = make
            recs = [json.loads(l) for l in out.read_text().splitlines()]
        return recs, backend

    def test_batch_resume_mid_chunk_gives_the_restarted_chunk_a_fresh_id(self):
        probs = h.problems()[:4]
        names = [p["name"] for p in probs]
        old = [{"name": names[0], "lang": "aleph", "rep": 1, "chunk": 0, "position": 0}]
        recs, backend = self._resume_with_old_records(old, names, ["no code"] * 3)
        self.assertEqual(len(recs), 4)
        self.assertEqual(len({(r["chunk"], r["position"]) for r in recs}), 4)
        restarted = recs[1:]
        self.assertTrue(restarted[0].get("chunk_restarted"))
        self.assertEqual((restarted[0]["chunk"], restarted[0]["position"]), (2, 0))
        self.assertNotIn("chunk_restarted", recs[0])
        # the restarted chunk is a new conversation, so it gets the card again
        self.assertEqual(backend.starts, 2)
        self.assertIn("complete reference", backend.messages[0])
        self.assertIn("complete reference", backend.messages[1])
        self.assertTrue(backend.messages[2].startswith("Next problem"))

    def test_batch_resume_at_a_chunk_boundary_keeps_natural_chunk_ids(self):
        probs = h.problems()[:4]
        names = [p["name"] for p in probs]
        old = [{"name": names[0], "lang": "aleph", "rep": 1, "chunk": 0, "position": 0},
               {"name": names[1], "lang": "aleph", "rep": 1, "chunk": 0, "position": 1}]
        recs, backend = self._resume_with_old_records(old, names, ["no code"] * 2)
        self.assertEqual([(r["chunk"], r["position"]) for r in recs[2:]], [(1, 0), (1, 1)])
        self.assertTrue(all("chunk_restarted" not in r for r in recs))
        self.assertEqual(backend.starts, 1)
        self.assertIn("complete reference", backend.messages[0])
        self.assertTrue(backend.messages[1].startswith("Next problem"))

    def test_second_runner_on_the_same_log_stops_before_any_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp, "log.jsonl")
            held = h.lock_output(out)
            try:
                proc = subprocess.run(
                    [sys.executable, str(h.HERE / "humaneval_ab.py"), "run",
                     "--model", "fake:unused.json", "--lang", "aleph", "--out", str(out),
                     "--rounds", "1", "--overhead", "0", "--limit", "1"],
                    capture_output=True, text=True, timeout=120)
            finally:
                h.unlock_output(held)
            self.assertEqual(proc.returncode, 1, proc.stderr)
            self.assertIn("another runner holds", proc.stderr)
            self.assertIn("log.jsonl.lock", proc.stderr)
            self.assertFalse(out.exists())

    def test_lock_is_released_when_the_run_ends(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp, "log.jsonl")

            class Backend:
                def start(self):
                    pass

                def send(self, message):
                    return "", {"steps": 1}

            saved = (h.make_backend, h.problems, h.git_head, h.time.sleep)
            h.make_backend = lambda spec, wd: Backend()
            h.problems = lambda: [self.prob]
            h.git_head = lambda: "deadbeef"
            h.time.sleep = lambda s: None
            try:
                h.cmd_run(argparse.Namespace(out=str(out), llms=None, model="fake:x", lang="aleph",
                                             rep=1, rounds=1, only=None, limit=None, overhead=0))
            finally:
                h.make_backend, h.problems, h.git_head, h.time.sleep = saved
            held = h.lock_output(out)
            h.unlock_output(held)

class ClaudeBackendTest(unittest.TestCase):
    CANNED = {
        "result": "```aleph\nfn main() {}\n```",
        "session_id": "sess-1",
        "is_error": False,
        "total_cost_usd": 0.0123,
        "usage": {
            "input_tokens": 10, "cache_read_input_tokens": 20, "cache_creation_input_tokens": 30,
            "output_tokens": 100, "output_tokens_details": {"thinking_tokens": 60},
        },
    }

    def _fake_claude(self, root, canned):
        script = root / "bin" / "claude"
        script.parent.mkdir()
        json_path = root / "canned.json"
        json_path.write_text(json.dumps(canned), encoding="utf-8")
        argv_path = root / "argv.jsonl"
        script.write_text(
            f"#!{sys.executable}\n"
            "import json, sys\n"
            f"with open({str(argv_path)!r}, 'a', encoding='utf-8') as f:\n"
            "    f.write(json.dumps(sys.argv) + '\\n')\n"
            f"print(open({str(json_path)!r}, encoding='utf-8').read())\n",
            encoding="utf-8")
        script.chmod(0o755)
        return script, argv_path

    def test_argv_has_flags_and_resume_only_on_second_send(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            script, argv_path = self._fake_claude(root, self.CANNED)
            workdir = root / "work"
            with mock.patch.dict(os.environ, {"CLAUDE_BIN": str(script)}):
                backend = h.make_backend("claude:claude-haiku-5-5", str(workdir))
                self.assertIsInstance(backend, h.ClaudeBackend)
                self.assertTrue(workdir.is_dir())
                text1, _ = backend.send("one")
                text2, _ = backend.send("two")
            argv = [json.loads(line) for line in argv_path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(text1, text2)
        self.assertEqual(text1, self.CANNED["result"])
        base = [str(script), "-p", "--model", "claude-haiku-5-5", "--output-format", "json",
                "--tools", "", "--strict-mcp-config", "--setting-sources", "",
                "--system-prompt", "You are a programmer. Answer with code only, as asked."]
        self.assertEqual(argv[0], base + ["one"])
        self.assertEqual(argv[1], base + ["--resume", "sess-1", "two"])

    def test_usage_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            script, _ = self._fake_claude(root, self.CANNED)
            with mock.patch.dict(os.environ, {"CLAUDE_BIN": str(script)}):
                backend = h.ClaudeBackend("claude-haiku-5-5", str(root / "work"))
                text, usage = backend.send("hi")
        self.assertEqual(text, self.CANNED["result"])
        self.assertEqual(usage["input"], 10)
        self.assertEqual(usage["cache_read"], 20)
        self.assertEqual(usage["cache_write"], 30)
        self.assertEqual(usage["reasoning"], 60)
        self.assertEqual(usage["output"], 40)
        self.assertEqual(usage["steps"], 1)
        self.assertEqual(usage["cost"], 0.0123)
        self.assertEqual(usage["reasoning_text"], "")
        self.assertNotIn("error", usage)

    def test_missing_thinking_details_counts_zero(self):
        canned = dict(self.CANNED, usage={"input_tokens": 1, "output_tokens": 100})
        calls = []

        def fake_run_cmd(args, cwd, timeout=20):
            calls.append(args)
            return 0, json.dumps(canned)
        run_cmd, h.run_cmd = h.run_cmd, fake_run_cmd
        try:
            with tempfile.TemporaryDirectory() as tmp:
                backend = h.ClaudeBackend("claude-haiku-5-5", tmp)
                text, usage = backend.send("hi")
        finally:
            h.run_cmd = run_cmd
        self.assertTrue(text)
        self.assertEqual((usage["reasoning"], usage["output"]), (0, 100))
        self.assertIn("--tools", calls[0])

    def test_error_result_retries_then_raises_and_keeps_prior_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            script, argv_path = self._fake_claude(root, dict(self.CANNED, is_error=True))
            sleep, h.time.sleep = h.time.sleep, lambda s: None
            try:
                with mock.patch.dict(os.environ, {"CLAUDE_BIN": str(script)}):
                    backend = h.ClaudeBackend("claude-haiku-5-5", str(root / "work"))
                    backend.session = "good"
                    with self.assertRaises(h.BackendError):
                        backend.send("hi")
                    self.assertEqual(backend.session, "good")
                    calls = argv_path.read_text(encoding="utf-8").splitlines()
            finally:
                h.time.sleep = sleep
        self.assertEqual(len(calls), 5)


RACKET_GOOD = {
    "HumanEval_0_has_close_elements": r'''#lang racket

(define (has_close_elements numbers threshold)
  (define sorted (sort numbers <))
  (cond
    [(< (length sorted) 2) #f]
    [else
     (let loop ([i 0])
       (cond
         [(>= (+ i 1) (length sorted)) #f]
         [(< (- (list-ref sorted (+ i 1)) (list-ref sorted i)) threshold) #t]
         [else (loop (add1 i))]))]))
''',
    "HumanEval_1_separate_paren_groups": r'''#lang racket

(define (separate_paren_groups paren_string)
  (define (loop cs cur depth acc)
    (cond
      [(null? cs) (reverse acc)]
      [else
       (define c (car cs))
       (cond
         [(char=? c #\space) (loop (cdr cs) cur depth acc)]
         [(char=? c #\() (loop (cdr cs) (cons c cur) (add1 depth) acc)]
         [else
          (define depth2 (sub1 depth))
          (define cur2 (cons c cur))
          (if (= depth2 0)
              (loop (cdr cs) '() 0 (cons (list->string (reverse cur2)) acc))
              (loop (cdr cs) cur2 depth2 acc))])]))
  (loop (string->list paren_string) '() 0 '()))
''',
    "HumanEval_2_truncate_number": r'''#lang racket

(define (truncate_number number)
  (- number (floor number)))
''',
}

RACKET_BAD = {
    "HumanEval_0_has_close_elements": r'''#lang racket

(define (has_close_elements numbers threshold) #t)
''',
    "HumanEval_1_separate_paren_groups": r'''#lang racket

(define (separate_paren_groups paren_string) (list))
''',
    "HumanEval_2_truncate_number": r'''#lang racket

(define (truncate_number number) number)
''',
}

RACKET_FIXTURES = sorted(RACKET_GOOD)


class RacketCardTest(unittest.TestCase):
    def test_card_is_within_ten_percent_of_llms_in_tokens(self):
        card = h.RACKET_CARD.read_text(encoding="utf-8")
        llms = h.LLMS.read_text(encoding="utf-8")
        tokens = lambda text: (len(text) + 3) // 4  # `aleph tokens` chars4 estimate
        ratio = tokens(card) / tokens(llms)
        self.assertGreaterEqual(ratio, 0.9)
        self.assertLessEqual(ratio, 1.1)

    def test_card_structure_and_examples_outside_humaneval(self):
        card = h.RACKET_CARD.read_text(encoding="utf-8")
        lower = card.lower()
        for heading in ("what to write", "racket subset", "worked examples", "error-repair"):
            self.assertIn(heading, lower)
        for prob in h.problems():
            entry = h.racket_entry(prob["racket"])
            self.assertIsNotNone(entry)
            self.assertNotIn(f"(define ({entry} ", card)
            self.assertNotIn(f"(define ({entry})", card)

    def test_problem_set_pairs_every_aleph_problem_with_racket(self):
        probs = h.problems()
        self.assertEqual(len(probs), 156)
        self.assertTrue(all(p["racket"]["name"] == p["name"] for p in probs))
        self.assertTrue(all(p["racket"]["prompt"].startswith("#lang racket") for p in probs))
        self.assertTrue(all("(test-humaneval)" in p["racket"]["tests"] for p in probs))
        self.assertNotIn("HumanEval_103_rounded_avg", {p["name"] for p in probs})

    def test_result_metrics_reports_a_racket_only_log(self):
        rec = {"name": "p", "lang": "racket", "first": "pass", "final": "pass", "overhead": 0,
               "rounds": [{"usage": {"input": 10, "output": 2, "steps": 1}, "wall_s": 1.0, "code": "x"}]}
        rows = h.result_metrics([rec], overhead=0, resamples=10)
        by = {(x["name"], x.get("condition")): x for x in rows}
        self.assertEqual(by[("pass@1", "racket")]["value"], 1.0)
        self.assertEqual(by[("pass_final", "racket")]["value"], 1.0)
        self.assertEqual(by[("median wall-clock per session", "racket")]["value"], 1.0)


class RacketPathTest(unittest.TestCase):
    def test_relative_racket_is_resolved_to_an_absolute_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            binary = root / "bin" / "racket"
            binary.parent.mkdir()
            binary.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
            binary.chmod(0o755)
            expected = str(binary.resolve())
            previous = os.getcwd()
            os.chdir(root)
            try:
                with mock.patch.dict(os.environ, {"RACKET": "bin/racket"}):
                    resolved = h.resolve_racket()
            finally:
                os.chdir(previous)
        self.assertEqual(resolved, expected)

    def test_run_stops_before_the_first_call_without_a_racket_executable(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp, "log.jsonl")
            calls = []
            saved = (h.make_backend, h.RACKET_BIN)
            h.RACKET_BIN = str(pathlib.Path(tmp) / "missing-racket")
            h.make_backend = lambda spec, wd: calls.append(("backend", spec))
            try:
                with self.assertRaises(SystemExit) as caught:
                    h.cmd_run(argparse.Namespace(out=str(out), llms=None, model="fake:x", lang="racket",
                                                 rep=1, rounds=1, only=None, limit=None, overhead=0,
                                                 no_card=False))
            finally:
                h.make_backend, h.RACKET_BIN = saved
            self.assertIn("not an executable file", str(caught.exception))
            self.assertFalse(out.exists())
            self.assertEqual(calls, [])


class RacketABTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.racket = h.require_racket()
        except SystemExit as error:
            raise unittest.SkipTest(str(error))
        cls.probs = {p["name"]: p for p in h.problems()}

    def test_three_fixture_problems_known_good_and_bad(self):
        for name in RACKET_FIXTURES:
            prob = self.probs[name]
            with self.subTest(problem=name):
                ok, out = h.visible_check("racket", RACKET_GOOD[name], prob)
                self.assertTrue(ok, out)
                self.assertEqual(h.hidden_score("racket", RACKET_GOOD[name], prob), "pass")
                ok_bad, out_bad = h.visible_check("racket", RACKET_BAD[name], prob)
                self.assertFalse(ok_bad)
                self.assertTrue("FAILURE" in out_bad or "ERROR" in out_bad, out_bad)
                self.assertEqual(h.hidden_score("racket", RACKET_BAD[name], prob), "wrong")

    def test_syntax_and_unbound_errors_are_no_compile(self):
        prob = self.probs[RACKET_FIXTURES[0]]
        broken = "#lang racket\n\n(define (has_close_elements numbers threshold)\n"
        ok, out = h.visible_check("racket", broken, prob)
        self.assertFalse(ok)
        self.assertTrue(out.strip())
        self.assertEqual(h.hidden_score("racket", broken, prob), "no-compile")
        unbound = "#lang racket\n\n(define (has_close_elements numbers threshold) (missing numbers))\n"
        self.assertEqual(h.hidden_score("racket", unbound, prob), "no-compile")

    def test_card_is_sent_by_default_and_no_card_omits_it(self):
        prob = self.probs[RACKET_FIXTURES[0]]
        marker = h.RACKET_CARD.read_text(encoding="utf-8").splitlines()[0]
        for no_card in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                answers = pathlib.Path(tmp, "a.json")
                answers.write_text(json.dumps([block(RACKET_GOOD[RACKET_FIXTURES[0]], "racket")]))
                backend = h.FakeBackend(str(answers))
                with mock.patch.object(h, "visible_check", return_value=(True, "")), \
                        mock.patch.object(h, "hidden_score", return_value="pass"):
                    rounds = h.session(backend, "racket", prob, 1, no_card=no_card)
            with self.subTest(no_card=no_card):
                self.assertEqual(rounds[0]["hidden"], "pass")
                self.assertIn(prob["racket"]["prompt"], backend.messages[0])
                if no_card:
                    self.assertNotIn(marker, backend.messages[0])
                else:
                    self.assertIn(marker, backend.messages[0])

    def test_run_records_card_and_no_card_provenance(self):
        prob = self.probs[RACKET_FIXTURES[0]]
        marker = h.RACKET_CARD.read_text(encoding="utf-8").splitlines()[0]
        card_sha = hashlib.sha256(h.RACKET_CARD.read_bytes()).hexdigest()[:16]
        for no_card in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                out = pathlib.Path(tmp, "log.jsonl")
                answers = pathlib.Path(tmp, "a.json")
                answers.write_text(json.dumps([block(RACKET_GOOD[RACKET_FIXTURES[0]], "racket")]))
                backend = h.FakeBackend(str(answers))
                saved = (h.make_backend, h.problems, h.git_head)
                h.make_backend = lambda spec, wd: backend
                h.problems = lambda: [prob]
                h.git_head = lambda: "deadbeef"
                try:
                    args = argparse.Namespace(out=str(out), llms=None, model="fake:x", lang="racket",
                                              rep=1, rounds=1, only=None, limit=None, overhead=0,
                                              no_card=no_card)
                    with mock.patch.object(h, "visible_check", return_value=(True, "")), \
                            mock.patch.object(h, "hidden_score", return_value="pass"):
                        h.cmd_run(args)
                finally:
                    h.make_backend, h.problems, h.git_head = saved
                rec = json.loads(out.read_text(encoding="utf-8"))
                sent = backend.messages[0]
            with self.subTest(no_card=no_card):
                self.assertEqual(rec["lang"], "racket")
                self.assertEqual(rec["first"], "pass")
                self.assertEqual(rec["final"], "pass")
                if no_card:
                    self.assertIsNone(rec["llms_sha256"])
                    self.assertTrue(rec["no_card"])
                    self.assertNotIn(marker, sent)
                else:
                    self.assertEqual(rec["llms_sha256"], card_sha)
                    self.assertNotIn("no_card", rec)
                    self.assertIn(marker, sent)


if __name__ == "__main__":
    unittest.main()
