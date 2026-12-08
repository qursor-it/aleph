#!/usr/bin/env python3
"""T-109 report: the EXP-002 P2 baseline arm at rep 2.

Reads `experiments/results/EXP-002-full-base-r2.jsonl`, which two concurrent
runners wrote to (T-109 note, T-126), and reports the arm using the first
record per (name, rep); the duplicate records are counted separately with
their first/final agreement. Conventions as in the T-107 report:

- raw input = input + cache_read + cache_write, summed over a session's
  rounds; no calibration overhead is subtracted.
- tokens/solved = (raw input + output + reasoning) / final passes.
- median and mean reasoning are per session, summed over its rounds.

Offline and standard library only.

usage:
  python3 r2report.py                    # the rep-2 base log, text report
  python3 r2report.py LOG.jsonl          # any run log with the same schema
  python3 r2report.py --json             # one JSON object
  python3 test_r2report.py               # offline tests
"""
import argparse
import json
import pathlib
import statistics
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_LOG = REPO / "experiments" / "results" / "EXP-002-full-base-r2.jsonl"


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def first_per_key(records):
    """The first record in file order for every (name, rep), insertion-ordered."""
    first = {}
    for rec in records:
        first.setdefault((rec["name"], rec["rep"]), rec)
    return first


def duplicate_agreement(records):
    groups = {}
    for rec in records:
        groups.setdefault((rec["name"], rec["rep"]), []).append(rec)
    dups = {k: v for k, v in groups.items() if len(v) > 1}
    mismatches = []
    for (name, rep) in sorted(dups):
        sessions = [[r["first"], r["final"]] for r in dups[(name, rep)]]
        if len({tuple(s) for s in sessions}) > 1:
            mismatches.append({"name": name, "rep": rep, "sessions": sessions})
    return {
        "records": len(records),
        "unique": len(groups),
        "duplicate_keys": len(dups),
        "extra_records": len(records) - len(groups),
        "max_copies": max((len(v) for v in dups.values()), default=0),
        "first_agree": sum(1 for v in dups.values() if len({r["first"] for r in v}) == 1),
        "final_agree": sum(1 for v in dups.values() if len({r["final"] for r in v}) == 1),
        "mismatches": mismatches,
    }


def session_tokens(rec):
    """Raw input, output and reasoning tokens of one session."""
    raw_in = out = reasoning = 0
    for rd in rec["rounds"]:
        usage = rd.get("usage", {})
        raw_in += usage.get("input", 0) + usage.get("cache_read", 0) + usage.get("cache_write", 0)
        out += usage.get("output", 0)
        reasoning += usage.get("reasoning", 0)
    return raw_in, out, reasoning


def _median(values):
    return statistics.median(values) if values else None


def arm_stats(records):
    rows = [(rec, session_tokens(rec)) for rec in records]
    n = len(rows)
    pass1 = sum(rec["first"] == "pass" for rec, _ in rows)
    final = sum(rec["final"] == "pass" for rec, _ in rows)
    rounds = sum(len(rec["rounds"]) for rec, _ in rows)
    raw_in = sum(t[0] for _, t in rows)
    out = sum(t[1] for _, t in rows)
    reasoning = sum(t[2] for _, t in rows)
    total = raw_in + out + reasoning
    largest = sorted(
        ({"name": rec["name"], "rep": rec["rep"], "raw_in": t[0], "out": t[1],
          "reasoning": t[2], "rounds": len(rec["rounds"]), "error": rec.get("error")}
         for rec, t in rows),
        key=lambda s: -(s["raw_in"] + s["out"] + s["reasoning"]),
    )[:3]
    dist = {}
    for rec, _ in rows:
        dist[len(rec["rounds"])] = dist.get(len(rec["rounds"]), 0) + 1
    return {
        "n": n,
        "pass1": pass1,
        "final": final,
        "rounds": rounds,
        "rounds_per_session": rounds / n if n else None,
        "raw_in": raw_in,
        "out": out,
        "reasoning": reasoning,
        "total": total,
        "tokens_per_solved": total / final if final else None,
        "median_reasoning": _median([t[2] for _, t in rows]),
        "mean_reasoning": statistics.mean(t[2] for _, t in rows) if rows else None,
        "median_raw_in": _median([t[0] for _, t in rows]),
        "median_out": _median([t[1] for _, t in rows]),
        "rounds_dist": dict(sorted(dist.items())),
        "errors": [{"name": rec["name"], "error": rec["error"]} for rec, _ in rows if rec.get("error")],
        "largest": largest,
    }


def _num(value, digits=1):
    return "n/a" if value is None else f"{value:.{digits}f}"


def format_report(records, source):
    dup = duplicate_agreement(records)
    stats = arm_stats(list(first_per_key(records).values()))
    n = stats["n"]
    lines = [
        f"source {source}",
        f"records {dup['records']}, unique (name, rep) {dup['unique']}, "
        f"duplicate keys {dup['duplicate_keys']} (extra records {dup['extra_records']}, "
        f"max copies {dup['max_copies']}), first agreement {dup['first_agree']}/"
        f"{dup['duplicate_keys']}, final agreement {dup['final_agree']}/{dup['duplicate_keys']}",
    ]
    for m in dup["mismatches"]:
        lines.append(f"  mismatch {m['name']} rep {m['rep']}: {m['sessions']}")
    lines += [
        "",
        f"arm n {n}, pass@1 {stats['pass1']}/{n} ({_num(100 * stats['pass1'] / n if n else None)}%), "
        f"final {stats['final']}/{n} ({_num(100 * stats['final'] / n if n else None)}%), "
        f"rounds/session {_num(stats['rounds_per_session'], 3)}",
        f"median reasoning {_num(stats['median_reasoning'])} tokens, "
        f"mean {_num(stats['mean_reasoning'])} tokens, total {stats['reasoning']} tokens",
        f"median raw input {_num(stats['median_raw_in'])} tokens, "
        f"median output {_num(stats['median_out'])} tokens",
        f"tokens/solved (raw in + out + reasoning) "
        f"{_num(stats['tokens_per_solved'], 0)} "
        f"= {stats['total']} / {stats['final']} solved",
        f"round distribution {stats['rounds_dist']}",
    ]
    for e in stats["errors"]:
        lines.append(f"error session {e['name']}: {e['error']}")
    for s in stats["largest"]:
        lines.append(f"largest session {s['name']} rep {s['rep']}: raw in {s['raw_in']}, "
                     f"out {s['out']}, reasoning {s['reasoning']}, rounds {s['rounds']}")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("log", nargs="?", default=str(DEFAULT_LOG))
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    records = load(a.log)
    if a.json:
        print(json.dumps({"source": a.log, "duplicates": duplicate_agreement(records),
                          "arm": arm_stats(list(first_per_key(records).values()))}, indent=1))
    else:
        print(format_report(records, a.log))


if __name__ == "__main__":
    sys.exit(main())
