#!/usr/bin/env python3
"""Offline tests for r2report.py: synthetic logs only, no model, no hidden tests."""
import json
import os
import tempfile
import unittest

import r2report as r


def session(name, rounds=((100, 10, 20),), first="pass", final="pass", rep=2, error=None):
    rec = {"name": name, "rep": rep, "first": first, "final": final, "rounds": []}
    for raw_in, out, reas in rounds:
        rec["rounds"].append({"usage": {"input": raw_in, "cache_read": 0, "cache_write": 0,
                                        "output": out, "reasoning": reas, "steps": 1}})
    if error:
        rec["error"] = error
    return rec


class Duplicates(unittest.TestCase):
    def test_counts_and_agreement(self):
        recs = [
            session("A", first="pass", final="pass"),
            session("A", first="pass", final="pass"),
            session("B", first="pass", final="pass"),
            session("B", first="no-compile", final="pass"),
            session("C", first="pass", final="pass"),
            session("C", first="wrong", final="wrong"),
            session("D"),
        ]
        d = r.duplicate_agreement(recs)
        self.assertEqual(d["records"], 7)
        self.assertEqual(d["unique"], 4)
        self.assertEqual(d["duplicate_keys"], 3)
        self.assertEqual(d["extra_records"], 3)
        self.assertEqual(d["max_copies"], 2)
        self.assertEqual(d["first_agree"], 1)
        self.assertEqual(d["final_agree"], 2)
        self.assertEqual(len(d["mismatches"]), 2)
        self.assertEqual(d["mismatches"][0]["name"], "B")
        self.assertEqual(d["mismatches"][0]["sessions"], [["pass", "pass"], ["no-compile", "pass"]])
        self.assertEqual(d["mismatches"][1]["sessions"], [["pass", "pass"], ["wrong", "wrong"]])

    def test_first_per_key_keeps_file_order(self):
        recs = [session("A", rounds=((1, 0, 0),)), session("A", rounds=((2, 0, 0),)), session("B")]
        first = r.first_per_key(recs)
        self.assertEqual(list(first), [("A", 2), ("B", 2)])
        self.assertEqual(first[("A", 2)]["rounds"][0]["usage"]["input"], 1)


class Stats(unittest.TestCase):
    def test_tokens_and_medians(self):
        recs = [
            session("A", rounds=((100, 10, 20),)),
            session("B", rounds=((50, 5, 10), (60, 6, 12))),
            session("C", rounds=((70, 7, 14),), first="wrong", final="wrong"),
        ]
        s = r.arm_stats(recs)
        self.assertEqual(s["n"], 3)
        self.assertEqual(s["pass1"], 2)
        self.assertEqual(s["final"], 2)
        self.assertEqual(s["rounds"], 4)
        self.assertEqual(s["raw_in"], 280)
        self.assertEqual(s["out"], 28)
        self.assertEqual(s["reasoning"], 56)
        self.assertEqual(s["total"], 364)
        self.assertEqual(s["tokens_per_solved"], 182.0)
        self.assertEqual(s["median_reasoning"], 20)
        self.assertEqual(s["mean_reasoning"], 56 / 3)
        self.assertEqual(s["median_raw_in"], 100)
        self.assertEqual(s["median_out"], 10)
        self.assertEqual(s["rounds_dist"], {1: 2, 2: 1})
        self.assertEqual(s["errors"], [])

    def test_error_session_and_largest(self):
        recs = [
            session("A", rounds=((10, 1, 2),)),
            session("B", rounds=((900, 0, 0),), first="error", final="error", error="empty answer"),
        ]
        s = r.arm_stats(recs)
        self.assertEqual(s["errors"], [{"name": "B", "error": "empty answer"}])
        self.assertEqual(s["largest"][0]["name"], "B")
        self.assertEqual(s["largest"][0]["raw_in"], 900)
        self.assertEqual(s["tokens_per_solved"], s["total"] / 1)

    def test_empty_log(self):
        s = r.arm_stats([])
        self.assertEqual(s["n"], 0)
        self.assertIsNone(s["tokens_per_solved"])
        self.assertIsNone(s["median_reasoning"])

    def test_duplicates_do_not_inflate_stats(self):
        recs = [session("A", rounds=((100, 10, 20),)), session("A", rounds=((100, 10, 20),))]
        s = r.arm_stats(list(r.first_per_key(recs).values()))
        self.assertEqual(s["n"], 1)
        self.assertEqual(s["total"], 130)


class Report(unittest.TestCase):
    def test_format_report_has_duplicates_and_tokens(self):
        recs = [session("A"), session("A"), session("B", first="wrong", final="wrong")]
        text = r.format_report(recs, "fixture.jsonl")
        self.assertIn("fixture.jsonl", text)
        self.assertIn("duplicate keys 1", text)
        self.assertIn("tokens/solved", text)
        self.assertIn("n 2", text)

    def test_json_round_trip(self):
        recs = [session("A")]
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "log.jsonl")
            with open(path, "w") as f:
                for rec in recs:
                    f.write(json.dumps(rec) + "\n")
            self.assertEqual(r.load(path), recs)


if __name__ == "__main__":
    unittest.main()
