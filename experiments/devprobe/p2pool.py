#!/usr/bin/env python3
"""T-112 report: the pooled three-rep P2 confirmation, parens vs base.

Reads the six full-set logs EXP-002-full-{base,parens}-r{1,2,3}.jsonl. The
rep-2 base log was written by concurrent runners (T-109), so every log is
reduced to the first record per (name, rep) before aggregation.

Conventions, the same as T-107/T-109/T-110/T-111:
- raw input = input + cache_read + cache_write, summed over a session's
  rounds; no calibration overhead is subtracted.
- tokens/solved = (raw input + output + reasoning) / final passes.
- median and mean reasoning are per session, summed over its rounds.
- adoption is the share of sessions whose final code has a `(` outside
  string literals (the T-108/T-110 counting rule).

The pooled table aggregates all three reps per problem; the paired
bootstrap resamples the 156 problems with replacement, keeps all reps of a
problem together, and recomputes the aggregate on every draw (10,000
resamples by default, seed 0).

Offline and standard library only.

usage:
  python3 p2pool.py                 # markdown report on stdout
  python3 p2pool.py --json          # one JSON object
  python3 p2pool.py --resamples 200 --seed 0
  python3 test_p2pool.py            # offline tests
"""
import argparse
import json
import os
import random
import statistics

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RESULTS = os.path.join(ROOT, "experiments", "results")
ARMS = {
    "base": [
        "EXP-002-full-base-r1.jsonl",
        "EXP-002-full-base-r2.jsonl",
        "EXP-002-full-base-r3.jsonl",
    ],
    "parens": [
        "EXP-002-full-parens-r1.jsonl",
        "EXP-002-full-parens-r2.jsonl",
        "EXP-002-full-parens-r3.jsonl",
    ],
}
REPS = (1, 2, 3)


def load_log(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def first_per_key(records):
    """The first record in file order for every (name, rep), insertion-ordered."""
    first = {}
    for rec in records:
        first.setdefault((rec["name"], rec["rep"]), rec)
    return first


def session_stats(rec):
    """One session's solved flags and summed usage (raw input, no overhead)."""
    raw_in = out = reasoning = 0
    for rd in rec["rounds"]:
        u = rd.get("usage", {})
        raw_in += u.get("input", 0) + u.get("cache_read", 0) + u.get("cache_write", 0)
        out += u.get("output", 0)
        reasoning += u.get("reasoning", 0)
    return {
        "name": rec["name"],
        "rep": rec["rep"],
        "first": rec["first"] == "pass",
        "solved": rec["final"] == "pass",
        "raw_in": raw_in,
        "out": out,
        "reasoning": reasoning,
        "tokens": raw_in + out + reasoning,
        "rounds": len(rec["rounds"]),
        "adopted": has_paren_outside_strings(final_code(rec)),
        "error": rec.get("error"),
    }


def final_code(rec):
    return rec["rounds"][-1].get("code", "") if rec["rounds"] else ""


def has_paren_outside_strings(code):
    """True if `code` has a `(` outside double-quoted string literals."""
    in_string = False
    escaped = False
    for ch in code:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch == "(":
            return True
    return False


def arm_metrics(stats):
    n = len(stats)
    final = sum(1 for s in stats if s["solved"])
    return {
        "n": n,
        "pass1_count": sum(1 for s in stats if s["first"]),
        "pass1": sum(1 for s in stats if s["first"]) / n if n else None,
        "final_pass": final,
        "final": final / n if n else None,
        "rounds_per_session": sum(s["rounds"] for s in stats) / n if n else None,
        "median_reasoning": statistics.median(s["reasoning"] for s in stats) if n else None,
        "mean_reasoning": sum(s["reasoning"] for s in stats) / n if n else None,
        "tokens_total": sum(s["tokens"] for s in stats),
        "tokens_solved": sum(s["tokens"] for s in stats) / final if final else None,
        "adoption_count": sum(1 for s in stats if s["adopted"]),
        "adoption": sum(1 for s in stats if s["adopted"]) / n if n else None,
        "errors": [{"name": s["name"], "rep": s["rep"], "error": s["error"]}
                   for s in stats if s["error"]],
    }


def load_arm(arm, results_dir=RESULTS):
    """Per-rep stats and integrity notes for one arm; first record per key."""
    per_rep = {}
    integrity = []
    for rep, filename in zip(REPS, ARMS[arm]):
        path = os.path.join(results_dir, filename)
        records = load_log(path)
        first = first_per_key(records)
        unique = sum(1 for (_, r) in first if r == rep)
        integrity.append({
            "arm": arm,
            "rep": rep,
            "file": filename,
            "records": len(records),
            "unique_keys": len(first),
            "duplicate_keys": len(records) - len(first),
            "rep_keys": unique,
        })
        per_rep[rep] = [session_stats(rec) for (_, r), rec in first.items() if r == rep]
    return per_rep, integrity


def by_name(stats):
    out = {}
    for s in stats:
        out.setdefault(s["name"], []).append(s)
    return out


def _quantile(vals, q):
    return vals[min(len(vals) - 1, int(q * len(vals)))]


def _common(m_a, m_b):
    names = sorted(set(m_a) & set(m_b))
    if not names:
        raise SystemExit("no problems in common between the two arms")
    return names


def ratio_tokens_solved(stats_a, stats_b, resamples=10000, seed=0):
    """Ratio (a/b) of pooled tokens/solved, paired by problem."""
    ma, mb = by_name(stats_a), by_name(stats_b)
    names = _common(ma, mb)

    def per_solved(m, sample):
        rows = [x for n in sample for x in m[n]]
        return sum(x["tokens"] for x in rows) / max(sum(1 for x in rows if x["solved"]), 1)

    point_a, point_b = per_solved(ma, names), per_solved(mb, names)
    rng = random.Random(seed)
    vals = []
    for _ in range(resamples):
        sample = [rng.choice(names) for _ in names]
        vals.append(per_solved(ma, sample) / per_solved(mb, sample))
    vals.sort()
    return {
        "problems": len(names),
        "a": round(point_a, 1),
        "b": round(point_b, 1),
        "ratio": round(point_a / point_b, 4),
        "delta_pct": round((point_a / point_b - 1) * 100, 2),
        "ci95": [round(_quantile(vals, 0.025), 4), round(_quantile(vals, 0.975), 4)],
        "resamples": resamples,
        "seed": seed,
    }


def ratio_mean_reasoning(stats_a, stats_b, resamples=10000, seed=0):
    """Ratio (a/b) of the pooled mean reasoning per session, paired by problem."""
    ma, mb = by_name(stats_a), by_name(stats_b)
    names = _common(ma, mb)

    def mean_reasoning(m, sample):
        rows = [x for n in sample for x in m[n]]
        return sum(x["reasoning"] for x in rows) / len(rows)

    point_a, point_b = mean_reasoning(ma, names), mean_reasoning(mb, names)
    rng = random.Random(seed)
    vals = []
    for _ in range(resamples):
        sample = [rng.choice(names) for _ in names]
        vals.append(mean_reasoning(ma, sample) / mean_reasoning(mb, sample))
    vals.sort()
    return {
        "problems": len(names),
        "a": round(point_a, 1),
        "b": round(point_b, 1),
        "ratio": round(point_a / point_b, 4),
        "delta_pct": round((point_a / point_b - 1) * 100, 2),
        "ci95": [round(_quantile(vals, 0.025), 4), round(_quantile(vals, 0.975), 4)],
        "resamples": resamples,
        "seed": seed,
    }


def gap_pass1(stats_a, stats_b, resamples=10000, seed=0):
    """Difference a - b of pooled pass@1, in points, paired by problem."""
    ma, mb = by_name(stats_a), by_name(stats_b)
    names = _common(ma, mb)

    def rate(m, sample):
        rows = [x for n in sample for x in m[n]]
        return sum(1 for x in rows if x["first"]) / len(rows)

    point_a, point_b = rate(ma, names), rate(mb, names)
    rng = random.Random(seed)
    diffs = []
    for _ in range(resamples):
        sample = [rng.choice(names) for _ in names]
        diffs.append(rate(ma, sample) - rate(mb, sample))
    diffs.sort()
    return {
        "problems": len(names),
        "a": round(point_a, 4),
        "b": round(point_b, 4),
        "gap_points": round((point_a - point_b) * 100, 2),
        "ci95_points": [round(_quantile(diffs, 0.025) * 100, 2),
                        round(_quantile(diffs, 0.975) * 100, 2)],
        "resamples": resamples,
        "seed": seed,
    }


def build_report(resamples=10000, seed=0, results_dir=RESULTS, exclude=()):
    exclude = set(exclude)
    raw = {}
    arms = {}
    integrity = []
    for arm in ARMS:
        per_rep, notes = load_arm(arm, results_dir)
        integrity += notes
        raw[arm] = {rep: [s for s in per_rep[rep] if s["name"] not in exclude]
                    for rep in REPS}
        arms[arm] = {
            "per_rep": {rep: arm_metrics(raw[arm][rep]) for rep in REPS},
            "pooled": arm_metrics([s for rep in REPS for s in raw[arm][rep]]),
        }
    pooled = {arm: [s for rep in REPS for s in raw[arm][rep]] for arm in ARMS}
    return {
        "integrity": integrity,
        "excluded": sorted(exclude),
        "arms": arms,
        "parens_vs_base": {
            "tokens_solved": ratio_tokens_solved(
                pooled["parens"], pooled["base"], resamples, seed),
            "mean_reasoning": ratio_mean_reasoning(
                pooled["parens"], pooled["base"], resamples, seed),
            "pass1": gap_pass1(
                pooled["parens"], pooled["base"], resamples, seed),
        },
    }


def _num(value, digits=1):
    return "n/a" if value is None else f"{value:.{digits}f}"


def format_report(report):
    lines = ["# P2 pooled report (T-112)", ""]
    if report.get("excluded"):
        lines.append(f"excluded problems: {', '.join(report['excluded'])}")
        lines.append("")
    for note in report["integrity"]:
        lines.append(
            f"- {note['arm']} rep {note['rep']}: {note['records']} records, "
            f"{note['unique_keys']} unique (name, rep), "
            f"{note['duplicate_keys']} duplicate keys (first record kept); "
            f"{note['rep_keys']} sessions of rep {note['rep']}"
        )
    lines += ["", "## Per rep", "",
              "| arm | rep | n | pass@1 | final | rounds/session | median reasoning | mean reasoning | tokens/solved | adoption |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for arm in ARMS:
        for rep in REPS:
            m = report["arms"][arm]["per_rep"][rep]
            lines.append(
                f"| {arm} | {rep} | {m['n']} | {m['pass1_count']}/{m['n']} "
                f"({_num(100 * m['pass1'])}%) | {m['final_pass']}/{m['n']} "
                f"({_num(100 * m['final'])}%) | {_num(m['rounds_per_session'], 3)} | "
                f"{_num(m['median_reasoning'])} | {_num(m['mean_reasoning'])} | "
                f"{_num(m['tokens_solved'], 0)} | {m['adoption_count']}/{m['n']} |"
            )
    lines += ["", "## Pooled (reps 1-3)", "",
              "| arm | n | pass@1 | final | rounds/session | median reasoning | mean reasoning | tokens/solved | adoption |",
              "|---|---|---|---|---|---|---|---|---|"]
    for arm in ARMS:
        m = report["arms"][arm]["pooled"]
        lines.append(
            f"| {arm} | {m['n']} | {m['pass1_count']}/{m['n']} "
            f"({_num(100 * m['pass1'])}%) | {m['final_pass']}/{m['n']} "
            f"({_num(100 * m['final'])}%) | {_num(m['rounds_per_session'], 3)} | "
            f"{_num(m['median_reasoning'])} | {_num(m['mean_reasoning'])} | "
            f"{_num(m['tokens_solved'], 0)} | {m['adoption_count']}/{m['n']} |"
        )
    b = report["parens_vs_base"]
    lines += ["", "## Parens vs base, pooled, paired bootstrap over problems", "",
              "| metric | base | parens | ratio | delta | 95% CI |",
              "|---|---|---|---|---|---|"]
    t = b["tokens_solved"]
    lines.append(f"| tokens/solved | {t['b']} | {t['a']} | {t['ratio']} | "
                 f"{t['delta_pct']}% | [{t['ci95'][0]}, {t['ci95'][1]}] |")
    r = b["mean_reasoning"]
    lines.append(f"| mean reasoning | {r['b']} | {r['a']} | {r['ratio']} | "
                 f"{r['delta_pct']}% | [{r['ci95'][0]}, {r['ci95'][1]}] |")
    p = b["pass1"]
    lines.append(f"| pass@1 | {_num(100 * p['b'])}% | {_num(100 * p['a'])}% | - | "
                 f"{p['gap_points']:+} pts | [{p['ci95_points'][0]}, {p['ci95_points'][1]}] |")
    lines += ["", f"resamples {t['resamples']}, seed {t['seed']}, problems {t['problems']}"]
    for arm in ARMS:
        for e in report["arms"][arm]["pooled"]["errors"]:
            lines.append(f"error session {arm} rep {e['rep']} {e['name']}: {e['error']}")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--json", action="store_true")
    p.add_argument("--resamples", type=int, default=10000)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--exclude", action="append", default=[],
                   help="problem name to leave out of every table (repeatable)")
    a = p.parse_args(argv)
    report = build_report(a.resamples, a.seed, exclude=a.exclude)
    if a.json:
        print(json.dumps(report, indent=1))
    else:
        print(format_report(report))


if __name__ == "__main__":
    main()
