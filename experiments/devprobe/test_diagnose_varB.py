#!/usr/bin/env python3
"""Offline tests for diagnose_varB.py: synthetic logs, no compiler, no hidden tests."""
import os
import stat
import tempfile
import unittest

import diagnose_varB as d


def session(name, lang, code="", first="pass", check="", rep=1):
    return {
        "name": name,
        "lang": lang,
        "rep": rep,
        "first": first,
        "rounds": [{"round": 1, "code": code, "check": check}],
    }


class ParseCheckTest(unittest.TestCase):
    def test_error_codes_only(self):
        text = (
            '{"code":"F001","severity":"warning","msg":"w"}\n'
            '{"code":"P002","severity":"error","msg":"e"}\n'
            "not json\n"
        )
        self.assertEqual(d.error_codes(text), ["P002"])

    def test_empty_and_malformed(self):
        self.assertEqual(d.error_codes(""), [])
        self.assertEqual(d.error_codes("[]\n"), [])


class MultilineDocTest(unittest.TestCase):
    def test_multiline_doc_is_detected(self):
        code = 'fn f x:i64 -> i64\n doc "one\ntwo"\n x'
        self.assertTrue(d.has_multiline_doc(code))

    def test_closed_doc_is_not_detected(self):
        code = 'fn f x:i64 -> i64\n doc "one line"\n x'
        self.assertFalse(d.has_multiline_doc(code))

    def test_two_docs_second_multiline(self):
        code = 'fn f x:i64 -> i64\n doc "ok"\n x\nfn g x:i64 -> i64\n doc "a\nb"\n x'
        self.assertTrue(d.has_multiline_doc(code))


class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.binary = os.path.join(self.tmp.name, "aleph")
        with open(self.binary, "w", encoding="utf-8") as f:
            f.write(
                "#!/bin/sh\n"
                'case "$1" in\n'
                "  check)\n"
                '    grep -q BAD "$3" && { echo \'{"code":"P002","severity":"error","msg":"bad"}\'; exit 1; }\n'
                "    exit 0\n"
                "    ;;\n"
                "  fmt)\n"
                '    grep -q FENCE "$2" && exit 1\n'
                '    cat "$2"\n'
                "    ;;\n"
                "esac\n"
            )
        os.chmod(self.binary, os.stat(self.binary).st_mode | stat.S_IEXEC)

    def tearDown(self):
        self.tmp.cleanup()

    def test_replay_groups_codes_and_fmt(self):
        recs = [
            session("p1", "aleph", "BAD", first="no-compile"),
            session("p2", "aleph", "good", first="pass"),
            session("p3", "aleph", "FENCE", first="no-compile"),
        ]
        rows = d.replay(d.failed(recs), self.binary, self.tmp.name)
        self.assertEqual([r["name"] for r in rows], ["p1", "p3"])
        by = {r["name"]: r for r in rows}
        self.assertEqual(by["p1"]["codes_raw"], ["P002"])
        self.assertEqual(by["p1"]["codes_fmt"], ["P002"])
        self.assertEqual(by["p3"]["codes_raw"], [])
        self.assertFalse(by["p3"]["fmt"])
        self.assertEqual(by["p3"]["codes_fmt"], [])  # fmt failed: raw stands in

    def test_group_by_first_code(self):
        rows = [
            {"name": "a", "codes_fmt": ["P002", "P001"]},
            {"name": "b", "codes_fmt": ["P002"]},
            {"name": "c", "codes_fmt": []},
        ]
        self.assertEqual(d.group_first_code(rows), {"P002": 2, "clean": 1})


class LoadTest(unittest.TestCase):
    def test_filters_name_and_language(self):
        recs = [
            session("a", "aleph"),
            session("a", "python"),
            session("b", "aleph"),
        ]
        got = d.select(recs, names={"a"}, lang="aleph")
        self.assertEqual([(r["name"], r["lang"]) for r in got], [("a", "aleph")])
        got_all = d.select(recs, names={"a", "b"}, lang=None)
        self.assertEqual(len(got_all), 3)


class BootstrapTest(unittest.TestCase):
    def test_point_and_deterministic_ci(self):
        a = [session(f"p{i}", "aleph", first=("pass" if i % 2 else "wrong")) for i in range(1, 6)]
        b = [session(f"p{i}", "aleph", first="pass") for i in range(1, 6)]
        r1 = d.paired_bootstrap(a, b, resamples=200, seed=7)
        r2 = d.paired_bootstrap(a, b, resamples=200, seed=7)
        self.assertEqual(r1, r2)
        self.assertEqual(r1["problems"], 5)
        self.assertAlmostEqual(r1["a"], 0.6)
        self.assertAlmostEqual(r1["b"], 1.0)
        self.assertAlmostEqual(r1["gap"], -0.4)
        self.assertLessEqual(r1["ci95"][0], r1["gap"])
        self.assertGreaterEqual(r1["ci95"][1], r1["gap"])

    def test_identical_arms_have_zero_gap(self):
        a = [session("p1", "aleph"), session("p2", "aleph", first="wrong")]
        b = [session("p1", "aleph"), session("p2", "aleph", first="wrong")]
        r = d.paired_bootstrap(a, b, resamples=100, seed=1)
        self.assertEqual(r["gap"], 0.0)
        self.assertEqual(r["ci95"], [0.0, 0.0])
        self.assertEqual(r["p_gap_ge_0"], 1.0)


if __name__ == "__main__":
    unittest.main()
