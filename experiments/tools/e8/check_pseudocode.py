#!/usr/bin/env python3
"""Check the E8 pseudocode files (T-143, card E8 in experiments/explore/).

Usage:
  python3 experiments/tools/e8/check_pseudocode.py [DIR]

DIR defaults to experiments/explore/E8-pseudocode. Every one of the 50
E8 hard-suite tasks must have a non-empty <task>.md file with numbered steps, at most
60 lines, no Python keywords used as code (def , import , lambda) and no line
ending with a colon. Standard library only, offline.

Exit status 0 when clean, 1 with one problem per line on stderr otherwise.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
DEFAULT_DIR = ROOT / "experiments" / "explore" / "E8-pseudocode"

TASKS = (
    "a-algo-account-merge",
    "a-algo-bank-queue",
    "a-algo-islands",
    "a-algo-knapsack",
    "a-algo-life-rules",
    "a-algo-mark-sweep",
    "a-algo-shortest-route",
    "a-algo-toposort",
    "a-algo-vending",
    "a-files-dedupe-contacts",
    "a-files-inventory-backorders",
    "a-files-ledger",
    "a-files-line-diff",
    "a-files-log-router",
    "a-files-patch-apply",
    "a-files-room-bookings",
    "a-files-word-index",
    "a-text-bracket-check",
    "a-text-expr-eval",
    "a-text-ini-normalize",
    "a-text-justify",
    "a-text-log-sessions",
    "a-text-markdown-toc",
    "a-text-rle",
    "a-text-template-render",
    "b-data-budget-variance",
    "b-data-dedupe-contacts",
    "b-data-grade-report",
    "b-data-histogram",
    "b-data-inventory-ledger",
    "b-data-payroll-fixed",
    "b-data-pivot-table",
    "b-data-quoted-csv-select",
    "b-data-reconcile",
    "b-data-region-sales",
    "b-data-room-conflicts",
    "b-data-time-buckets",
    "b-data-top-per-category",
    "b-json-config-merge",
    "b-json-diff",
    "b-json-flatten-depth",
    "b-json-install-order",
    "b-json-order-groups",
    "b-json-org-budget",
    "b-json-patch-apply",
    "b-json-path-query",
    "b-json-records-to-csv",
    "b-json-schema-check",
    "b-json-sessionize",
    "b-json-typed-csv",
)

MAX_LINES = 60
KEYWORD_RE = re.compile(r"(?:\bdef\s|\bimport\s|\blambda\b)")
NUMBERED_RE = re.compile(r"^\s*\d+\.\s+\S")


def check_text(text, name="pseudocode"):
    """Problems found in one pseudocode text (deterministic order)."""
    problems = []
    lines = text.splitlines()
    if not lines:
        problems.append(f"{name}: empty file")
        return problems
    if len(lines) > MAX_LINES:
        problems.append(f"{name}: {len(lines)} lines (limit {MAX_LINES})")
    if not any(NUMBERED_RE.match(line) for line in lines):
        problems.append(f"{name}: no numbered steps")
    for number, line in enumerate(lines, 1):
        match = KEYWORD_RE.search(line)
        if match:
            keyword = match.group(0).strip()
            problems.append(
                f"{name} line {number}: Python keyword {keyword!r} used as code")
        if line.rstrip().endswith(":"):
            problems.append(f"{name} line {number}: line ends with ':'")
    return problems


def check_dir(directory):
    """Problems found in a pseudocode directory, including missing files."""
    directory = pathlib.Path(directory)
    if not directory.is_dir():
        return [f"{directory}: not a directory"]
    problems = []
    present = set()
    for path in sorted(directory.glob("*.md")):
        present.add(path.name)
        if path.stem not in TASKS:
            problems.append(f"{path.name}: not one of the 50 E8 hard-suite tasks")
            continue
        problems.extend(check_text(path.read_text(encoding="utf-8"), path.stem))
    for task in TASKS:
        if f"{task}.md" not in present:
            problems.append(f"{task}.md: missing")
    return problems


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    directory = pathlib.Path(args[0]) if args else DEFAULT_DIR
    problems = check_dir(directory)
    if problems:
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1
    print(f"ok: {len(TASKS)} pseudocode files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
