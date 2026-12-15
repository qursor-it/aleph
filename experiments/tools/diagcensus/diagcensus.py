#!/usr/bin/env python3
"""Diagnostic census for harness logs (T-138).

Usage:
  python3 experiments/tools/diagcensus/diagcensus.py LOG... [--aleph PATH] [--json] [--out FILE]

For every `round` record with `check_ok` false, reruns `aleph check --json`
on the recorded program from a temp file and tabulates the first diagnostic
code, its message, the source text at its line/col (first 6 chars), and the
full set of diagnostic codes per round. Standard library only, offline.
"""
import argparse
import collections
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[3]
DEFAULT_ALEPH = ROOT / "target" / "debug" / "aleph"
SOURCE_WIDTH = 6
MARKDOWN_FIRST_DIAGNOSTIC_LIMIT = 20


def absolute_path(value):
    """Absolute path for value; a bare name is searched on PATH (T-133)."""
    value = str(value)
    if os.sep not in value and (os.altsep is None or os.altsep not in value):
        found = shutil.which(value)
        return str(pathlib.Path(found).resolve()) if found else value
    return str(pathlib.Path(value).expanduser().resolve())


def resolve_aleph(value=None):
    if value is None:
        value = os.environ.get("ALEPH") or str(DEFAULT_ALEPH)
    return absolute_path(value)


def require_aleph(value=None):
    path = resolve_aleph(value)
    if not (os.path.isfile(path) and os.access(path, os.X_OK)):
        raise ValueError(
            f"ALEPH={path} is not an executable file; build the compiler with "
            f"`cargo build` or point ALEPH at the binary's absolute path")
    return path


def source_at(program, line, col, width=SOURCE_WIDTH):
    if not isinstance(line, int) or not isinstance(col, int):
        return ""
    if line < 1 or col < 1:
        return ""
    lines = program.split("\n")
    if line > len(lines):
        return ""
    text = lines[line - 1]
    return text[col - 1:col - 1 + width]


def check_program(aleph, source, timeout=60):
    with tempfile.TemporaryDirectory() as workdir:
        path = os.path.join(workdir, "program.aph")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(source)
        try:
            proc = subprocess.run(
                [aleph, "check", "--json", path],
                capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as error:
            return [{"code": "CRASH", "severity": "error",
                     "msg": f"cannot run checker: {error}"}]
    diagnostics = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict):
            diagnostics.append(value)
    if proc.returncode != 0 and not diagnostics:
        diagnostics.append({"code": "CRASH", "severity": "error",
                            "msg": "check failed without diagnostics"})
    return diagnostics


def _first_code_rows(details):
    counts = collections.Counter(item["first_code"] for item in details)
    return [{"code": code, "rounds": count}
            for code, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def _first_diagnostic_rows(details):
    counts = collections.Counter(
        (item["first_code"], item["first_msg"], item["source"]) for item in details)
    return [
        {"code": code, "msg": msg, "source": source, "rounds": count}
        for (code, msg, source), count
        in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]


def _code_set_rows(details):
    counts = collections.Counter(tuple(item["codes"]) for item in details)
    return [{"codes": list(codes), "rounds": count}
            for codes, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def summarize(details, rounds, failed_rounds):
    return {
        "rounds": rounds,
        "failed_rounds": failed_rounds,
        "first_code": _first_code_rows(details),
        "first_diagnostics": _first_diagnostic_rows(details),
        "code_sets": _code_set_rows(details),
    }


def analyze_log(path, check):
    rounds = 0
    failed_rounds = 0
    details = []
    with pathlib.Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("event") != "round":
                continue
            rounds += 1
            if record.get("check_ok") is not False:
                continue
            failed_rounds += 1
            program = record.get("program") or ""
            diagnostics = check(program)
            if diagnostics:
                first = diagnostics[0]
                code = first.get("code") or "?"
                msg = first.get("msg") or ""
                line_no = first.get("line")
                col = first.get("col")
                source = source_at(program, line_no, col)
                codes = sorted({d.get("code") for d in diagnostics if d.get("code")})
            else:
                code = "OK"
                msg = "checks clean with current compiler"
                line_no = None
                col = None
                source = ""
                codes = []
            details.append({
                "task": record.get("task"),
                "seed": record.get("seed"),
                "round": record.get("round"),
                "run_id": record.get("run_id"),
                "first_code": code,
                "first_msg": msg,
                "line": line_no,
                "col": col,
                "source": source,
                "codes": codes,
            })
    result = {
        "path": str(path),
        "rounds": rounds,
        "failed_rounds": failed_rounds,
        "first_code": _first_code_rows(details),
        "first_diagnostics": _first_diagnostic_rows(details),
        "code_sets": _code_set_rows(details),
        "details": details,
    }
    return result


def analyze_logs(paths, check):
    logs = []
    all_details = []
    for path in paths:
        log = analyze_log(path, check)
        logs.append(log)
        all_details.extend(log["details"])
    totals = summarize(all_details,
                       sum(log["rounds"] for log in logs),
                       sum(log["failed_rounds"] for log in logs))
    return {"logs": logs, "totals": totals}


def _cell(text):
    return str(text).replace("|", "\\|")


def render_json(report):
    return json.dumps(report, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def render_markdown(report):
    totals = report["totals"]
    lines = [
        "# Diagnostic census",
        "",
        f"Rounds: {totals['rounds']}, check_ok false: {totals['failed_rounds']}",
    ]
    if len(report["logs"]) != 1:
        lines += ["", "## Logs", "", "| file | rounds | check_ok false |", "|---|---:|---:|"]
        for log in report["logs"]:
            lines.append(f"| {_cell(log['path'])} | {log['rounds']} | {log['failed_rounds']} |")
    lines += ["", "## First diagnostic code", "", "| code | rounds |", "|---|---:|"]
    for row in totals["first_code"]:
        lines.append(f"| {_cell(row['code'])} | {row['rounds']} |")
    lines += [
        "",
        "## First diagnostic",
        "",
        "| code | message | source (first 6 chars at line:col) | rounds |",
        "|---|---|---|---:|",
    ]
    first_rows = totals["first_diagnostics"]
    for row in first_rows[:MARKDOWN_FIRST_DIAGNOSTIC_LIMIT]:
        source = json.dumps(row["source"], ensure_ascii=False)
        lines.append(
            f"| {_cell(row['code'])} | {_cell(row['msg'])} | {_cell(source)} | {row['rounds']} |")
    if len(first_rows) > MARKDOWN_FIRST_DIAGNOSTIC_LIMIT:
        lines.append("")
        lines.append(f"Showing top {MARKDOWN_FIRST_DIAGNOSTIC_LIMIT} of {len(first_rows)} rows; "
                     "use --json for all.")
    lines += ["", "## Codes per round", "", "| codes | rounds |", "|---|---:|"]
    for row in totals["code_sets"]:
        codes = ", ".join(row["codes"]) if row["codes"] else "(none)"
        lines.append(f"| {_cell(codes)} | {row['rounds']} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+", metavar="LOG")
    parser.add_argument("--aleph", help="aleph binary (default: $ALEPH or target/debug/aleph)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of markdown")
    parser.add_argument("--out", help="write output here instead of stdout")
    args = parser.parse_args(argv)
    try:
        aleph = require_aleph(args.aleph)
    except ValueError as error:
        sys.exit(str(error))
    try:
        report = analyze_logs(args.logs, lambda source: check_program(aleph, source))
    except (OSError, ValueError) as error:
        sys.exit(str(error))
    text = render_json(report) if args.json else render_markdown(report)
    if args.out:
        pathlib.Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
