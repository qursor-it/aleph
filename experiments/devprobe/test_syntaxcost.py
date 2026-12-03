#!/usr/bin/env python3
"""Offline tests for syntaxcost.py: synthetic reasoning fixtures only."""
import contextlib
import io
import json
import os
import tempfile
import unittest

import syntaxcost as s


def session(name, lang, text, rounds=1):
    return {"name": name, "lang": lang,
            "rounds": [{"round": 1, "reasoning_text": text}] * rounds}


class SyntaxCostTest(unittest.TestCase):
    def con(self, text):
        return set(s.classify_text(text)["matched"])

    def test_nested_call_arity(self):
        self.assertIn("nested-call-arity", self.con("parse the arity of nested calls"))

    def test_let(self):
        self.assertIn("let", self.con("the let expression binds x"))

    def test_if(self):
        self.assertIn("if", self.con("in the body the `if` line returns"))

    def test_lam(self):
        self.assertIn("lam", self.con("the lam binder inside the expression"))

    def test_list_literal(self):
        self.assertIn("list", self.con("a list literal [1 2] is an expression"))

    def test_operators(self):
        self.assertIn("operators", self.con("the operator + is infix"))

    def test_type_annotation(self):
        self.assertIn("type", self.con("syntax: the header annotation n:i64"))

    def test_blocks(self):
        self.assertIn("blocks", self.con("indentation of the aleph block"))

    def test_line_without_a_construct_is_other(self):
        c = s.classify_text("the syntax is odd")
        self.assertEqual(c["lines"], 1)
        self.assertEqual(c["primary"]["other"], len("the syntax is odd"))

    def test_non_syntax_lines_are_ignored(self):
        c = s.classify_text("the task is to compute the output\nlet x")
        self.assertEqual(c["lines"], 0)
        self.assertEqual(c["total"], 0)

    def test_blank_lines_are_not_counted(self):
        c = s.classify_text("parse arity\n\n   \n")
        self.assertEqual(c["lines"], 1)
        self.assertEqual(c["total"], len("parse arity"))

    def test_priority_assigns_a_line_once(self):
        line = "the let expression has arity 2"
        c = s.classify_text(line)
        self.assertIn("let", c["matched"])
        self.assertIn("nested-call-arity", c["matched"])
        self.assertEqual(c["primary"]["nested-call-arity"], len(line))
        self.assertEqual(c["primary"]["let"], 0)
        self.assertEqual(sum(c["primary"].values()), c["total"])

    def test_missing_reasoning_text_is_empty(self):
        c = s.classify_session({"name": "x", "lang": "aleph", "rounds": [{"round": 1}]})
        self.assertEqual(c["total"], 0)
        self.assertEqual(c["lines"], 0)

    def test_session_joins_all_rounds(self):
        text = s.reasoncls.reasoning_text(
            {"rounds": [{"reasoning_text": "parse arity"},
                        {"reasoning_text": "the syntax is odd"}]})
        c = s.classify_text(text)
        self.assertEqual(c["lines"], 2)
        self.assertEqual(c["total"], len("parse arity") + len("the syntax is odd"))

    def test_aggregate_filters_language_and_sums(self):
        sessions = [
            session("a", "aleph", "parse arity"),
            session("b", "aleph", "the syntax is odd"),
            session("p", "python", "parse arity"),
        ]
        agg = s.aggregate(sessions, "aleph")
        self.assertEqual(agg["sessions"], 2)
        self.assertEqual(agg["lines"], 2)
        self.assertEqual(agg["chars"], len("parse arity") + len("the syntax is odd"))
        rows = {row["construct"]: row for row in agg["rows"]}
        self.assertEqual(rows["nested-call-arity"]["sessions"], 1)
        self.assertEqual(rows["nested-call-arity"]["matched_share"], 100 * len("parse arity") / agg["chars"])
        self.assertEqual(rows["let"]["sessions"], 0)
        self.assertEqual(rows["other"]["sessions"], 0)

    def test_table_has_every_construct(self):
        agg = s.aggregate([session("a", "aleph", "parse arity")], "aleph")
        text = s.table(agg)
        for construct in s.CONSTRUCTS + ["other"]:
            self.assertIn(construct, text)

    def test_quotes_are_short_and_deduplicated(self):
        text = "parse arity " + "x" * 300 + "\nparse arity " + "x" * 300
        picked = s.quotes([session("a", "aleph", text)], "aleph", 2, width=40)
        self.assertEqual(len(picked["nested-call-arity"]), 1)
        self.assertLessEqual(len(picked["nested-call-arity"][0][1]), 40)

    def test_cli_reads_multiple_jsonl_fixtures(self):
        with tempfile.TemporaryDirectory() as d:
            paths = []
            for i, text in enumerate(["parse arity", "the syntax is odd"]):
                path = os.path.join(d, f"log{i}.jsonl")
                with open(path, "w") as f:
                    f.write(json.dumps(session(f"a{i}", "aleph", text)) + "\n")
                paths.append(path)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(s.main(paths + ["--lang", "aleph", "--quotes", "1"]), 0)
            self.assertIn("nested-call-arity", out.getvalue())

    def test_real_log_shape_if_present(self):
        path = os.path.join(os.path.dirname(__file__), "..", "results",
                            "EXP-002-reasoning.jsonl")
        if not os.path.exists(path):
            self.skipTest("reasoning log not present")
        sessions = [sess for sess in s.load(path) if sess["lang"] == "aleph"]
        self.assertEqual(len(sessions), 30)
        agg = s.aggregate(sessions, "aleph")
        self.assertGreater(agg["chars"], 0)
        rows = {row["construct"]: row for row in agg["rows"]}
        self.assertGreater(rows["nested-call-arity"]["matched_share"], 0)


if __name__ == "__main__":
    unittest.main()
