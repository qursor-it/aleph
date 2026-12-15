"""Offline tests for diagcensus.py: python3 -m unittest -v test_diagcensus."""
import json
import os
import pathlib
import stat
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import diagcensus  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
TOOL = HERE / "diagcensus.py"

FAKE_ALEPH = """#!/bin/sh
file="$3"
if grep -q LEXBAD "$file"; then
  printf '%s\\n' '{"code":"L002","severity":"error","line":1,"col":1,"msg":"invalid token"}'
  printf '%s\\n' '{"code":"L002","severity":"error","line":2,"col":1,"msg":"invalid token"}'
  exit 1
fi
if grep -q NONCANON "$file"; then
  printf '%s\\n' '{"code":"F001","severity":"warning","line":1,"col":1,"msg":"not in canonical form"}'
  printf '%s\\n' '{"code":"T001","severity":"error","line":2,"col":3,"msg":"type mismatch"}'
  exit 1
fi
if grep -q CRASHY "$file"; then
  exit 1
fi
exit 0
"""


def write_log(directory, name, records):
    path = pathlib.Path(directory) / name
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")
    return str(path)


def write_fake_aleph(directory):
    path = pathlib.Path(directory) / "fake-aleph"
    path.write_text(FAKE_ALEPH, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return str(path)


def round_record(task="t", seed=1, number=1, check_ok=False, program="ok\n"):
    return {"event": "round", "task": task, "seed": seed, "round": number,
            "check_ok": check_ok, "program": program}


class SourceAtTest(unittest.TestCase):
    def test_slices_six_characters_from_line_and_column(self):
        self.assertEqual(diagcensus.source_at("abcdefgh\n", 1, 1), "abcdef")
        self.assertEqual(diagcensus.source_at("abcdefgh\n", 1, 3), "cdefgh")
        self.assertEqual(diagcensus.source_at("ab\ncd\n", 2, 2), "d")
        self.assertEqual(diagcensus.source_at("ab\n", 1, 5), "")
        self.assertEqual(diagcensus.source_at("ab\n", 3, 1), "")
        self.assertEqual(diagcensus.source_at("ab\n", None, 1), "")
        self.assertEqual(diagcensus.source_at("ab\n", 1, None), "")


class CensusTest(unittest.TestCase):
    def fake_check(self, source):
        if "LEXBAD" in source:
            return [
                {"code": "L002", "msg": "invalid token", "line": 1, "col": 1},
                {"code": "L002", "msg": "invalid token", "line": 2, "col": 1},
            ]
        if "NONCANON" in source:
            return [
                {"code": "F001", "msg": "not in canonical form", "line": 1, "col": 1},
                {"code": "T001", "msg": "type mismatch", "line": 2, "col": 3},
            ]
        return []

    def test_only_false_check_ok_round_records_are_censused(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_log(directory, "log.jsonl", [
                round_record("t1", 1, 1, True, "print 1\n"),
                round_record("t1", 1, 2, False, "{abcdefgh LEXBAD\n"),
                round_record("t2", 1, 1, False, "  fn x\nNONCANON\n"),
                round_record("t2", 1, 2, False, "{abcdefgh LEXBAD\n"),
                {"event": "summary", "task": "t1", "passed": False},
            ])
            report = diagcensus.analyze_logs([path], self.fake_check)
        log = report["logs"][0]
        self.assertEqual((log["rounds"], log["failed_rounds"]), (4, 3))
        self.assertEqual(len(log["details"]), 3)
        totals = report["totals"]
        self.assertEqual((totals["rounds"], totals["failed_rounds"]), (4, 3))
        self.assertEqual(totals["first_code"], [
            {"code": "L002", "rounds": 2},
            {"code": "F001", "rounds": 1},
        ])
        self.assertEqual(totals["first_diagnostics"], [
            {"code": "L002", "msg": "invalid token", "source": "{abcde", "rounds": 2},
            {"code": "F001", "msg": "not in canonical form", "source": "  fn x", "rounds": 1},
        ])
        self.assertEqual(totals["code_sets"], [
            {"codes": ["L002"], "rounds": 2},
            {"codes": ["F001", "T001"], "rounds": 1},
        ])
        self.assertEqual(log["details"][0]["codes"], ["L002"])
        self.assertEqual(log["details"][1]["codes"], ["F001", "T001"])
        self.assertEqual(log["details"][1]["first_msg"], "not in canonical form")
        self.assertEqual((log["details"][1]["line"], log["details"][1]["col"]), (1, 1))

    def test_clean_rerun_is_recorded_as_ok(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_log(directory, "log.jsonl", [
                round_record(program="ok\n"),
            ])
            report = diagcensus.analyze_logs([path], self.fake_check)
        totals = report["totals"]
        self.assertEqual(totals["first_code"], [{"code": "OK", "rounds": 1}])
        self.assertEqual(totals["first_diagnostics"], [
            {"code": "OK", "msg": "checks clean with current compiler", "source": "", "rounds": 1},
        ])
        self.assertEqual(totals["code_sets"], [{"codes": [], "rounds": 1}])

    def test_markdown_is_short_but_json_keeps_every_row(self):
        records = [round_record("t", 1, number, False, f"u{number} LEXBAD\n")
                   for number in range(1, 26)]
        with tempfile.TemporaryDirectory() as directory:
            path = write_log(directory, "log.jsonl", records)
            report = diagcensus.analyze_logs([path], lambda source: [
                {"code": "L002", "msg": "invalid token", "line": 1, "col": 1}])
        markdown = diagcensus.render_markdown(report)
        self.assertIn("Showing top 20 of 25 rows; use --json for all.", markdown)
        self.assertEqual(markdown.count("| L002 | invalid token |"), 20)
        self.assertEqual(len(report["totals"]["first_diagnostics"]), 25)

    def test_multiple_logs_keep_per_log_counts_and_pooled_totals(self):
        with tempfile.TemporaryDirectory() as directory:
            first = write_log(directory, "a.jsonl", [
                round_record("a", 1, 1, False, "{abcdefgh LEXBAD\n"),
            ])
            second = write_log(directory, "b.jsonl", [
                round_record("b", 1, 1, False, "{abcdefgh LEXBAD\n"),
                round_record("b", 1, 2, False, "  fn x\nNONCANON\n"),
            ])
            report = diagcensus.analyze_logs([first, second], self.fake_check)
        self.assertEqual([(log["path"], log["failed_rounds"]) for log in report["logs"]],
                         [(first, 1), (second, 2)])
        self.assertEqual(report["totals"]["first_code"], [
            {"code": "L002", "rounds": 2},
            {"code": "F001", "rounds": 1},
        ])
        self.assertEqual(diagcensus.render_markdown(report),
                         diagcensus.render_markdown(report))


class BinaryTest(unittest.TestCase):
    def test_check_program_parses_json_lines_and_adds_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            fake = write_fake_aleph(directory)
            diags = diagcensus.check_program(fake, "{abcdefgh LEXBAD\n")
            self.assertEqual([d["code"] for d in diags], ["L002", "L002"])
            crash = diagcensus.check_program(fake, "CRASHY\n")
            self.assertEqual(crash[0]["code"], "CRASH")
            self.assertEqual(crash[0]["msg"], "check failed without diagnostics")
            self.assertEqual(diagcensus.check_program(fake, "ok\n"), [])

    def test_relative_aleph_is_resolved_to_an_absolute_path(self):
        with tempfile.TemporaryDirectory() as directory:
            fake = write_fake_aleph(directory)
            previous = os.getcwd()
            try:
                os.chdir(directory)
                resolved = diagcensus.resolve_aleph("./fake-aleph")
            finally:
                os.chdir(previous)
        self.assertTrue(os.path.isabs(resolved))
        self.assertEqual(resolved, fake)

    def test_missing_aleph_raises_a_clear_error(self):
        with self.assertRaises(ValueError) as caught:
            diagcensus.require_aleph("/nonexistent/aleph")
        self.assertIn("is not an executable file", str(caught.exception))


class CliTest(unittest.TestCase):
    def test_cli_markdown_json_and_out_are_deterministic(self):
        with tempfile.TemporaryDirectory() as directory:
            fake = write_fake_aleph(directory)
            log = write_log(directory, "log.jsonl", [
                round_record("t1", 1, 1, True, "print 1\n"),
                round_record("t1", 1, 2, False, "{abcdefgh LEXBAD\n"),
                round_record("t2", 1, 1, False, "  fn x\nNONCANON\n"),
            ])
            command = [sys.executable, str(TOOL), log, "--aleph", fake]
            first = subprocess.run(command, capture_output=True, text=True)
            second = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(first.stdout, second.stdout)
            self.assertIn("Rounds: 3, check_ok false: 2", first.stdout)
            self.assertIn('| L002 | invalid token | "{abcde" | 1 |', first.stdout)
            self.assertIn('| F001 | not in canonical form | "  fn x" | 1 |', first.stdout)
            self.assertIn("| F001, T001 | 1 |", first.stdout)

            json_first = subprocess.run(command + ["--json"], capture_output=True, text=True)
            json_second = subprocess.run(command + ["--json"], capture_output=True, text=True)
            self.assertEqual(json_first.returncode, 0, json_first.stderr)
            self.assertEqual(json_first.stdout, json_second.stdout)
            report = json.loads(json_first.stdout)
            self.assertEqual(report["totals"]["failed_rounds"], 2)
            self.assertEqual(report["logs"][0]["details"][0]["first_code"], "L002")

            out = pathlib.Path(directory) / "report.json"
            written = subprocess.run(command + ["--json", "--out", str(out)],
                                     capture_output=True, text=True)
            self.assertEqual(written.returncode, 0, written.stderr)
            self.assertEqual(written.stdout, "")
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")), report)

    def test_cli_accepts_relative_aleph_from_another_cwd(self):
        with tempfile.TemporaryDirectory() as directory:
            write_fake_aleph(directory)
            log = write_log(directory, "log.jsonl", [
                round_record(program="{abcdefgh LEXBAD\n"),
            ])
            proc = subprocess.run([sys.executable, str(TOOL), log, "--aleph", "./fake-aleph"],
                                  cwd=directory, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Rounds: 1, check_ok false: 1", proc.stdout)

    def test_cli_rejects_a_missing_aleph(self):
        with tempfile.TemporaryDirectory() as directory:
            log = write_log(directory, "log.jsonl", [round_record()])
            proc = subprocess.run(
                [sys.executable, str(TOOL), log, "--aleph", "/nonexistent/aleph"],
                capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("is not an executable file", proc.stderr)


if __name__ == "__main__":
    unittest.main()
