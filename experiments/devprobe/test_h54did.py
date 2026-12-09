#!/usr/bin/env python3
"""Offline tests for h54did.py: synthetic logs only, no model, no hidden tests."""
import json
import os
import tempfile
import unittest

import h54did as h


def session(name, lang="aleph", rep=1, final="pass", first="pass", error=None):
    rec = {"name": name, "lang": lang, "rep": rep, "first": first, "final": final,
           "rounds": [{"usage": {}}]}
    if error:
        rec["error"] = error
    return rec


def write_log(path, records):
    with open(path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec) + "\n")


class KeysTest(unittest.TestCase):
    def test_first_per_key_keeps_file_order(self):
        recs = [session("A", rep=1), session("A", rep=2), session("A", rep=1, final="wrong")]
        first = h.first_per_key(recs)
        self.assertEqual(list(first), [("A", 1), ("A", 2)])
        self.assertEqual(first[("A", 1)]["final"], "pass")


class ArmTest(unittest.TestCase):
    def test_rates_per_problem_and_rep_filter(self):
        recs = [session("A", rep=1, final="pass"), session("A", rep=2, final="wrong"),
                session("B", rep=1, final="wrong"), session("B", rep=2, final="wrong"),
                session("A", lang="python", rep=1, final="wrong")]
        notes, rates = h.arm(recs, "aleph")
        self.assertEqual(notes["sessions"], 4)
        self.assertEqual(notes["duplicate_keys"], 0)
        self.assertEqual(notes["final_pass"], 1)
        self.assertEqual(rates, {"A": 0.5, "B": 0.0})
        notes1, rates1 = h.arm(recs, "aleph", 1)
        self.assertEqual(notes1["sessions"], 2)
        self.assertEqual(rates1, {"A": 1.0, "B": 0.0})

    def test_first_duplicate_record_wins(self):
        recs = [session("A", rep=1, final="pass"), session("A", rep=1, final="wrong")]
        notes, rates = h.arm(recs, "aleph")
        self.assertEqual(notes["duplicate_keys"], 1)
        self.assertEqual(notes["final_pass"], 1)
        self.assertEqual(rates, {"A": 1.0})

    def test_error_is_listed(self):
        notes, _ = h.arm([session("X", final="error", error="empty answer")], "aleph")
        self.assertEqual(notes["errors"], [{"name": "X", "rep": 1, "error": "empty answer"}])


class DidTest(unittest.TestCase):
    def test_point_estimates_pair_by_problem(self):
        # A: both arms drop 1 -> not in the drop; B: Aleph drops 1, Python doesn't.
        d = h.did({"A": 1.0, "B": 1.0}, {"A": 1.0, "B": 0.0},
                  {"A": 1.0, "B": 1.0}, {"A": 1.0, "B": 1.0}, resamples=50)
        self.assertEqual(d["aleph_drop"]["points"], 50.0)
        self.assertEqual(d["python_drop"]["points"], 0.0)
        self.assertEqual(d["did"]["points"], 50.0)
        # With two problems the percentile interval spans both single-problem draws.
        self.assertEqual(d["did"]["ci95_points"], [0.0, 100.0])

    def test_constant_when_every_problem_has_the_same_difference(self):
        af = {"A": 1.0, "B": 1.0}
        ab = {"A": 0.0, "B": 0.0}
        pf = {"A": 1.0, "B": 1.0}
        pb = {"A": 1.0, "B": 1.0}
        d = h.did(af, ab, pf, pb, resamples=100)
        self.assertEqual(d["did"]["points"], 100.0)
        self.assertEqual(d["did"]["ci95_points"], [100.0, 100.0])

    def test_only_common_problems_are_used(self):
        d = h.did({"A": 1.0, "Z": 1.0}, {"A": 0.0, "Z": 1.0},
                  {"A": 1.0, "Z": 1.0}, {"A": 1.0}, resamples=10)
        self.assertEqual(d["problems"], 1)
        self.assertEqual(d["aleph_drop"]["points"], 100.0)

    def test_bootstrap_is_deterministic(self):
        af = {"A": 1.0, "B": 0.0, "C": 1.0}
        ab = {"A": 0.0, "B": 1.0, "C": 1.0}
        pf = {"A": 1.0, "B": 1.0, "C": 0.0}
        pb = {"A": 1.0, "B": 1.0, "C": 0.0}
        one = h.did(af, ab, pf, pb, resamples=200, seed=7)
        two = h.did(af, ab, pf, pb, resamples=200, seed=7)
        self.assertEqual(one, two)


class BuildReportTest(unittest.TestCase):
    def test_report_on_synthetic_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rep in (1, 2, 3):
                write_log(os.path.join(tmp, f"EXP-002-full-base-r{rep}.jsonl"),
                          [session("A", rep=rep), session("B", rep=rep)])
                write_log(os.path.join(tmp, f"EXP-005-bare-aleph-r{rep}.jsonl"),
                          [session("A", rep=rep), session("B", rep=rep, final="wrong")])
                write_log(os.path.join(tmp, f"EXP-005-bare-python-r{rep}.jsonl"),
                          [session("A", lang="python", rep=rep),
                           session("B", lang="python", rep=rep)])
            write_log(os.path.join(tmp, "EXP-002-humaneval.jsonl"),
                      [session(n, lang="python", rep=rep, final="pass")
                       for rep in (1, 2, 3) for n in ("A", "B")])
            write_log(os.path.join(tmp, "EXP-002-e6-156-python-fresh.jsonl"),
                      [session("A", lang="python", rep=1), session("B", lang="python", rep=1)])
            report = h.build_report(resamples=20, results_dir=tmp)
        self.assertEqual(report["pooled"]["aleph_full"]["sessions"], 6)
        self.assertEqual(report["pooled"]["aleph_full"]["final_pass"], 6)
        self.assertEqual(report["pooled"]["aleph_bare"]["final_pass"], 3)
        self.assertEqual(report["pooled"]["python_full"]["final_pass"], 6)
        self.assertEqual(report["pooled"]["python_bare"]["final_pass"], 6)
        self.assertEqual(report["primary"]["aleph_drop"]["points"], 50.0)
        self.assertEqual(report["primary"]["python_drop"]["points"], 0.0)
        self.assertEqual(report["primary"]["did"]["points"], 50.0)
        self.assertEqual(report["primary"]["problems"], 2)
        self.assertEqual(report["matched_rep1"]["did"]["points"], 50.0)

    def test_report_uses_rep_one_for_the_matched_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rep in (1, 2, 3):
                write_log(os.path.join(tmp, f"EXP-002-full-base-r{rep}.jsonl"),
                          [session("A", rep=rep)])
                write_log(os.path.join(tmp, f"EXP-005-bare-aleph-r{rep}.jsonl"),
                          [session("A", rep=rep, final="pass" if rep == 1 else "wrong")])
                write_log(os.path.join(tmp, f"EXP-005-bare-python-r{rep}.jsonl"),
                          [session("A", lang="python", rep=rep)])
            write_log(os.path.join(tmp, "EXP-002-humaneval.jsonl"),
                      [session("A", lang="python", rep=rep) for rep in (1, 2, 3)])
            # matched full-feedback Python rep 1 fails: full - bare is -100 points.
            write_log(os.path.join(tmp, "EXP-002-e6-156-python-fresh.jsonl"),
                      [session("A", lang="python", rep=1, final="wrong")])
            report = h.build_report(resamples=10, results_dir=tmp)
        self.assertEqual(report["matched_rep1"]["python_drop"]["points"], -100.0)
        self.assertEqual(report["primary"]["python_drop"]["points"], 0.0)


if __name__ == "__main__":
    unittest.main()
