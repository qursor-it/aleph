#!/usr/bin/env python3
"""Offline tests for reasoncls.py: synthetic reasoning fixtures only."""
import contextlib
import io
import json
import os
import tempfile
import unittest

import reasoncls as r


def session(name, lang, text, rounds=1):
    return {"name": name, "lang": lang, "rounds": [{"round": 1, "reasoning_text": text}] * rounds}


class ReasonClassifyTest(unittest.TestCase):
    def tags(self, text):
        return set(r.classify_text(text)["tags"])

    def test_python_draft_from_block_and_code_lines(self):
        self.assertIn("python-draft", self.tags("```python\ndef f(x):\n    return x\n```"))
        self.assertIn("python-draft", self.tags("return sorted(xs)"))

    def test_syntax_markers(self):
        self.assertIn("syntax", self.tags("Need parse the prefix expression and its arity."))
        self.assertIn("syntax", self.tags("Parentheses are not allowed, indentation does not matter."))

    def test_spec_lookup_markers(self):
        self.assertIn("spec-lookup", self.tags("Does Aleph have a builtin for split? Check the spec."))
        self.assertIn("spec-lookup", self.tags("We have builtins: abs, at, cat."))
        self.assertIn("spec-lookup", self.tags("Read llms.txt and find the signature of fold."))

    def test_example_markers(self):
        self.assertIn("examples", self.tags("The expected value of this ex line is wrong."))
        self.assertIn("examples", self.tags("Each helper needs an example."))

    def test_problem_markers(self):
        self.assertIn("problem", self.tags("The task is to implement the algorithm for this input."))
        self.assertIn("problem", self.tags("We need to compute the output and loop over the list."))

    def test_plain_text_is_other(self):
        c = r.classify_text("zq")
        self.assertEqual(c["tags"], [])
        self.assertEqual(c["primary"]["other"], 2)

    def test_blank_lines_are_not_counted(self):
        c = r.classify_text("parse arity\n\n   \n")
        self.assertEqual(c["total"], len("parse arity"))

    def test_priority_assigns_overlapping_lines_once(self):
        c = r.classify_text("builtin filter with an ex line")
        self.assertEqual(c["primary"]["spec-lookup"], len("builtin filter with an ex line"))
        self.assertEqual(c["primary"]["examples"], 0)
        self.assertIn("examples", c["tags"])
        self.assertEqual(sum(c["primary"].values()), c["total"])

    def test_missing_reasoning_text_is_empty(self):
        c = r.classify_session({"name": "x", "lang": "aleph", "rounds": [{"round": 1}]})
        self.assertEqual(c["total"], 0)
        self.assertEqual(c["tags"], [])

    def test_session_joins_all_rounds(self):
        s = {"name": "x", "lang": "aleph",
             "rounds": [{"reasoning_text": "parse arity"}, {"reasoning_text": "task"}]}
        c = r.classify_session(s)
        self.assertEqual(c["total"], len("parse arity") + len("task"))
        self.assertEqual(c["rounds"], 2)

    def test_aggregate_filters_language_and_sums(self):
        sessions = [
            session("a", "aleph", "parse arity"),
            session("b", "aleph", "task"),
            session("p", "python", "return x"),
        ]
        agg = r.aggregate(sessions, "aleph")
        self.assertEqual(agg["sessions"], 2)
        self.assertEqual(agg["chars"], len("parse arity") + len("task"))
        rows = {row["category"]: row for row in agg["rows"]}
        self.assertEqual(rows["syntax"]["sessions"], 1)
        self.assertEqual(rows["problem"]["sessions"], 1)
        self.assertEqual(rows["python-draft"]["sessions"], 0)

    def test_table_has_every_category(self):
        agg = r.aggregate([session("a", "aleph", "parse arity")], "aleph")
        text = r.table(agg)
        for category in r.CATEGORIES + ["other"]:
            self.assertIn(category, text)

    def test_cli_reads_a_jsonl_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "log.jsonl")
            with open(path, "w") as f:
                for s in [session("a", "aleph", "parse arity"),
                          session("p", "python", "return x")]:
                    f.write(json.dumps(s) + "\n")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(r.main([path, "--lang", "aleph"]), 0)
                self.assertEqual(r.main([path, "--session", "a"]), 0)
                self.assertEqual(r.main([path, "--lang", "all", "--json"]), 0)

    def test_real_log_shape_if_present(self):
        path = os.path.join(os.path.dirname(__file__), "..", "results",
                            "EXP-002-reasoning.jsonl")
        if not os.path.exists(path):
            self.skipTest("reasoning log not present")
        sessions = r.load(path)
        self.assertEqual(len([s for s in sessions if s["lang"] == "aleph"]), 30)


if __name__ == "__main__":
    unittest.main()
