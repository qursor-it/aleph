#!/usr/bin/env python3
"""Offline tests for p2pool.py: synthetic logs only, no model, no hidden tests."""
import json
import os
import tempfile
import unittest

import p2pool as p


def session(name, rep=1, rounds=((100, 10, 20),), first="pass", final="pass",
            code="do print x\n", error=None):
    rec = {"name": name, "rep": rep, "first": first, "final": final, "rounds": []}
    for raw_in, out, reas in rounds:
        rec["rounds"].append({
            "usage": {"input": raw_in, "cache_read": 0, "cache_write": 0,
                      "output": out, "reasoning": reas},
            "code": code,
        })
    if error:
        rec["error"] = error
    return rec


class AdoptionTest(unittest.TestCase):
    def test_paren_outside_strings(self):
        self.assertTrue(p.has_paren_outside_strings("do print (show 1)\n"))
        self.assertFalse(p.has_paren_outside_strings('do print "(x)"\n'))
        self.assertFalse(p.has_paren_outside_strings("do print x\n"))
        # an escaped quote does not close the string
        self.assertTrue(p.has_paren_outside_strings('do print "a\\"(" (show 1)\n'))

    def test_final_code_is_the_last_round(self):
        rec = {"name": "A", "rep": 1, "first": "pass", "final": "pass", "rounds": [
            {"usage": {}, "code": "old"},
            {"usage": {}, "code": "new"},
        ]}
        self.assertEqual(p.final_code(rec), "new")


class KeysTest(unittest.TestCase):
    def test_first_per_key_keeps_file_order(self):
        recs = [session("A", rounds=((1, 0, 0),)), session("A", rounds=((2, 0, 0),)),
                session("B", rep=2)]
        first = p.first_per_key(recs)
        self.assertEqual(list(first), [("A", 1), ("B", 2)])
        self.assertEqual(first[("A", 1)]["rounds"][0]["usage"]["input"], 1)


class StatsTest(unittest.TestCase):
    def test_session_sums_all_usage_and_flags(self):
        rec = session("A", rounds=((100, 10, 20), (50, 5, 7)),
                      first="wrong", final="pass", code="do print (show 1)\n")
        rec["rounds"][0]["usage"].update({"cache_read": 4, "cache_write": 6})
        s = p.session_stats(rec)
        self.assertEqual(s["raw_in"], 160)
        self.assertEqual(s["out"], 15)
        self.assertEqual(s["reasoning"], 27)
        self.assertEqual(s["tokens"], 202)
        self.assertEqual(s["rounds"], 2)
        self.assertFalse(s["first"])
        self.assertTrue(s["solved"])
        self.assertTrue(s["adopted"])

    def test_arm_metrics(self):
        stats = [
            p.session_stats(session("A", rounds=((100, 10, 20),), code="(x)")),
            p.session_stats(session("B", rounds=((200, 20, 40),), first="wrong",
                                    final="wrong")),
        ]
        m = p.arm_metrics(stats)
        self.assertEqual(m["n"], 2)
        self.assertEqual(m["pass1_count"], 1)
        self.assertEqual(m["final_pass"], 1)
        self.assertEqual(m["tokens_total"], 390)
        self.assertEqual(m["tokens_solved"], 390.0)
        self.assertEqual(m["mean_reasoning"], 30.0)
        self.assertEqual(m["median_reasoning"], 30)
        self.assertEqual(m["rounds_per_session"], 1.0)
        self.assertEqual(m["adoption_count"], 1)


def stats(*records):
    return [p.session_stats(r) for r in records]


class BootstrapTest(unittest.TestCase):
    def test_tokens_ratio_point_and_constant_ci(self):
        a = stats(session("A", rounds=((100, 0, 0),)),
                  session("B", rounds=((200, 0, 0),), final="wrong"))
        b = stats(session("A", rounds=((50, 0, 0),)),
                  session("B", rounds=((50, 0, 0),)))
        r = p.ratio_tokens_solved(a, b, resamples=50, seed=1)
        self.assertEqual(r["a"], 300.0)
        self.assertEqual(r["b"], 50.0)
        self.assertEqual(r["ratio"], 6.0)
        self.assertLessEqual(r["ci95"][0], 6.0)
        self.assertGreaterEqual(r["ci95"][1], 6.0)

    def test_tokens_ratio_constant_when_everything_is_solved(self):
        a = stats(session("A", rounds=((100, 0, 0),)),
                  session("B", rounds=((100, 0, 0),)))
        b = stats(session("A", rounds=((50, 0, 0),)),
                  session("B", rounds=((50, 0, 0),)))
        r = p.ratio_tokens_solved(a, b, resamples=50, seed=1)
        self.assertEqual(r["ratio"], 2.0)
        self.assertEqual(r["ci95"], [2.0, 2.0])

    def test_mean_reasoning_ratio_point(self):
        a = stats(session("A", rounds=((0, 0, 10),)), session("B", rounds=((0, 0, 20),)))
        b = stats(session("A", rounds=((0, 0, 5),)), session("B", rounds=((0, 0, 5),)))
        r = p.ratio_mean_reasoning(a, b, resamples=50, seed=0)
        self.assertEqual(r["a"], 15.0)
        self.assertEqual(r["b"], 5.0)
        self.assertEqual(r["ratio"], 3.0)
        self.assertEqual(r["delta_pct"], 200.0)

    def test_pass1_gap_points(self):
        a = stats(session("A"), session("B"))
        b = stats(session("A"), session("B", first="wrong"))
        r = p.gap_pass1(a, b, resamples=50, seed=0)
        self.assertEqual(r["a"], 1.0)
        self.assertEqual(r["b"], 0.5)
        self.assertEqual(r["gap_points"], 50.0)

    def test_bootstrap_is_deterministic(self):
        a = stats(session("A", rounds=((10, 1, 1),)), session("B", rounds=((20, 2, 2),)))
        b = stats(session("A", rounds=((8, 1, 1),)), session("B", rounds=((9, 2, 2),)))
        one = p.ratio_tokens_solved(a, b, resamples=100, seed=7)
        two = p.ratio_tokens_solved(a, b, resamples=100, seed=7)
        self.assertEqual(one, two)


class BuildReportTest(unittest.TestCase):
    def _write(self, directory, filename, records):
        with open(os.path.join(directory, filename), "w", encoding="utf-8") as f:
            for rec in records:
                f.write(json.dumps(rec) + "\n")

    def test_pooled_counts_and_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            base = [
                ("EXP-002-full-base-r1.jsonl", [session("A", 1), session("B", 1)]),
                ("EXP-002-full-base-r2.jsonl",
                 [session("A", 2), session("B", 2), session("A", 2)]),
                ("EXP-002-full-base-r3.jsonl", [session("A", 3), session("B", 3)]),
            ]
            parens = [
                ("EXP-002-full-parens-r1.jsonl", [session("A", 1), session("B", 1)]),
                ("EXP-002-full-parens-r2.jsonl", [session("A", 2), session("B", 2)]),
                ("EXP-002-full-parens-r3.jsonl", [session("A", 3), session("B", 3)]),
            ]
            for filename, records in base + parens:
                self._write(d, filename, records)
            report = p.build_report(resamples=50, seed=0, results_dir=d)
        b2 = [x for x in report["integrity"] if x["arm"] == "base" and x["rep"] == 2][0]
        self.assertEqual(b2["records"], 3)
        self.assertEqual(b2["unique_keys"], 2)
        self.assertEqual(b2["duplicate_keys"], 1)
        self.assertEqual(report["arms"]["base"]["pooled"]["n"], 6)
        self.assertEqual(report["arms"]["parens"]["pooled"]["n"], 6)
        self.assertEqual(report["arms"]["base"]["pooled"]["final_pass"], 6)
        self.assertEqual(report["arms"]["parens"]["per_rep"][1]["n"], 2)
        self.assertEqual(report["parens_vs_base"]["tokens_solved"]["ratio"], 1.0)

    def test_exclude_removes_a_problem_everywhere(self):
        with tempfile.TemporaryDirectory() as d:
            for filename in p.ARMS["base"] + p.ARMS["parens"]:
                rep = int(filename[-7])
                self._write(d, filename, [session("A", rep), session("B", rep)])
            report = p.build_report(resamples=20, seed=0, results_dir=d,
                                    exclude=["B"])
        self.assertEqual(report["excluded"], ["B"])
        self.assertEqual(report["arms"]["base"]["pooled"]["n"], 3)
        self.assertEqual(report["arms"]["parens"]["pooled"]["n"], 3)
        self.assertEqual(report["parens_vs_base"]["tokens_solved"]["problems"], 1)


if __name__ == "__main__":
    unittest.main()
