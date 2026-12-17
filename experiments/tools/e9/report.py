#!/usr/bin/env python3
"""E9 Racket control report (T-146).

Reads the six E9 Haiku 5.5 logs (Racket without card and with card, reps 1-3)
and the C1 Haiku 5.5 Aleph and Python baseline logs, and reports per arm:
n, pass@1, final, rounds, tokens per solved, list USD per solved (sum of
`usage.cost`, the CLI list price), ratios to Aleph and Python with a paired
task bootstrap over the 156 problems (all reps of a problem kept together),
and the E9 card's criterion.

Conventions, the same as the T-120/T-122 Claude reports:
- net input = input + cache_read + cache_write - overhead * steps;
- tokens/solved = (net input + output + reasoning) / final passes;
- USD/solved = sum of the rounds' recorded `usage.cost` / final passes;
- the paired bootstrap resamples the 156 problems with replacement and keeps
  all records of a problem (its 3 reps) together; the ratio or gap is
  recomputed from the resampled totals on every draw.

Offline and standard library only.

usage:
  python3 report.py                    # markdown report on stdout
  python3 report.py --json             # one JSON object
  python3 report.py --resamples 2000 --seed 0
  python3 test_report.py               # offline tests
"""
import argparse
import glob
import json
import os
import random
import statistics

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
RESULTS = os.path.join(ROOT, "experiments", "results")
ARM_FILES = {
    "racket-nocard": "EXP-005-e9-haiku55-racket-nocard-r*.jsonl",
    "racket-card": "EXP-005-e9-haiku55-racket-card-r*.jsonl",
    "aleph": "EXP-005-haiku55-aleph-r*.jsonl",
    "python": "EXP-005-haiku55-python-r*.jsonl",
}
ARM_ORDER = ("racket-nocard", "racket-card", "aleph", "python")
PAIRS = (
    ("racket-card", "aleph"),
    ("racket-card", "python"),
    ("racket-nocard", "aleph"),
    ("racket-nocard", "python"),
    ("racket-card", "racket-nocard"),
)


def load_log(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_arms(results_dir=RESULTS):
    logs = {}
    for arm, pattern in ARM_FILES.items():
        records = []
        for path in sorted(glob.glob(os.path.join(results_dir, pattern))):
            records.extend(load_log(path))
        if not records:
            raise SystemExit(f"no logs for {arm}: {os.path.join(results_dir, pattern)}")
        logs[arm] = records
    return logs


def session_stats(rec, overhead=None):
    """One session's solved flags and summed usage, overhead removed per call."""
    if overhead is None:
        overhead = rec.get("overhead", 0)
    net = out = reas = cost = wall = 0.0
    for rd in rec["rounds"]:
        u = rd.get("usage", {})
        net += (
            u.get("input", 0) + u.get("cache_read", 0) + u.get("cache_write", 0)
            - overhead * u.get("steps", 1)
        )
        out += u.get("output", 0)
        reas += u.get("reasoning", 0)
        cost += u.get("cost", 0.0)
        wall += rd.get("wall_s", 0.0)
    return {
        "name": rec["name"],
        "rep": rec.get("rep"),
        "solved": rec["final"] == "pass",
        "first": rec["first"] == "pass",
        "rounds": len(rec["rounds"]),
        "net": net,
        "out": out,
        "reasoning": reas,
        "tokens": net + out + reas,
        "cost": cost,
        "wall": wall,
    }


def arm_metrics(stats):
    n = len(stats)
    final = sum(1 for s in stats if s["solved"])
    first = sum(1 for s in stats if s["first"])
    tokens = sum(s["tokens"] for s in stats)
    cost = sum(s["cost"] for s in stats)
    rounds = sum(s["rounds"] for s in stats)
    counts = {}
    for s in stats:
        counts[s["rounds"]] = counts.get(s["rounds"], 0) + 1
    return {
        "n": n,
        "pass1": first / n if n else 0.0,
        "pass1_count": first,
        "final": final / n if n else 0.0,
        "final_pass": final,
        "rounds": rounds,
        "rounds_mean": rounds / n if n else 0.0,
        "round_counts": {str(k): counts[k] for k in sorted(counts)},
        "net": round(sum(s["net"] for s in stats), 2),
        "out": round(sum(s["out"] for s in stats), 2),
        "reasoning": round(sum(s["reasoning"] for s in stats), 2),
        "tokens_total": round(tokens, 2),
        "tokens_solved": round(tokens / max(final, 1), 2),
        "cost_total": round(cost, 10),
        "usd_solved": round(cost / max(final, 1), 10),
        "wall_total": round(sum(s["wall"] for s in stats), 1),
        "median_reasoning": statistics.median(s["reasoning"] for s in stats) if stats else 0,
    }


def by_name(stats):
    out = {}
    for s in stats:
        out.setdefault(s["name"], []).append(s)
    return out


def _quantile(vals, q):
    return vals[min(len(vals) - 1, int(q * len(vals)))]


def ratio_bootstrap(arm_a, arm_b, key, resamples=10000, seed=0):
    """Ratio of per-solved aggregates (a/b), paired by problem."""
    ma, mb = by_name(arm_a), by_name(arm_b)
    names = sorted(set(ma) & set(mb))
    if not names:
        raise SystemExit("no problems in common between the two arms")

    def agg(m, sample):
        rows = [x for n in sample for x in m[n]]
        return sum(x[key] for x in rows), sum(1 for x in rows if x["solved"])

    ta, sa = agg(ma, names)
    tb, sb = agg(mb, names)
    point = (ta / max(sa, 1)) / (tb / max(sb, 1))

    rng = random.Random(seed)
    vals = []
    for _ in range(resamples):
        sample = [rng.choice(names) for _ in names]
        ra, sa2 = agg(ma, sample)
        rb, sb2 = agg(mb, sample)
        vals.append((ra / max(sa2, 1)) / (rb / max(sb2, 1)))
    vals.sort()
    return {
        "problems": len(names),
        "a_per_solved": round(ta / max(sa, 1), 6),
        "b_per_solved": round(tb / max(sb, 1), 6),
        "ratio": round(point, 4),
        "delta_pct": round((point - 1) * 100, 2),
        "ci95": [round(_quantile(vals, 0.025), 4), round(_quantile(vals, 0.975), 4)],
        "resamples": resamples,
        "seed": seed,
    }


def gap_bootstrap(arm_a, arm_b, key, resamples=10000, seed=0):
    """Difference a - b of a per-session rate (key `first` or `solved`), in points."""
    ma, mb = by_name(arm_a), by_name(arm_b)
    names = sorted(set(ma) & set(mb))
    if not names:
        raise SystemExit("no problems in common between the two arms")

    def rate(m, sample):
        vals = [bool(x[key]) for n in sample for x in m[n]]
        return sum(vals) / len(vals) if vals else 0.0

    point_a, point_b = rate(ma, names), rate(mb, names)
    rng = random.Random(seed)
    diffs = []
    for _ in range(resamples):
        sample = [rng.choice(names) for _ in names]
        diffs.append(rate(ma, sample) - rate(mb, sample))
    diffs.sort()
    gap = point_a - point_b
    return {
        "problems": len(names),
        "a": round(point_a, 4),
        "b": round(point_b, 4),
        "gap": round(gap, 4),
        "gap_points": round(gap * 100, 2),
        "ci95": [round(_quantile(diffs, 0.025), 4), round(_quantile(diffs, 0.975), 4)],
        "ci95_points": [
            round(_quantile(diffs, 0.025) * 100, 2),
            round(_quantile(diffs, 0.975) * 100, 2),
        ],
        "resamples": resamples,
        "seed": seed,
    }


def criterion(aleph_metrics, card_metrics, usd_ratio):
    """E9 card criterion: does the card carry the value, or the language?"""
    final_gap_points = round((card_metrics["final"] - aleph_metrics["final"]) * 100, 2)
    within_3 = final_gap_points >= -3.0
    not_higher = usd_ratio["ci95"][1] <= 1.10
    card_carries = bool(within_3 and not_higher)
    language_carries = bool(usd_ratio["ci95"][0] > 1.0)
    if card_carries and language_carries:
        verdict = "both (ratio interval inside 1.00-1.10)"
    elif card_carries:
        verdict = "the card carries the value"
    elif language_carries:
        verdict = "the language carries the value"
    else:
        verdict = "inconclusive"
    return {
        "final_gap_points": final_gap_points,
        "within_3_points": bool(within_3),
        "usd_ratio_ci95": usd_ratio["ci95"],
        "usd_not_higher_than_aleph": bool(not_higher),
        "card_carries_value": card_carries,
        "language_carries_value": language_carries,
        "verdict": verdict,
    }


def _meta(logs):
    meta = {}
    for arm in ARM_ORDER:
        rows = logs[arm]
        meta[arm] = {
            "records": len(rows),
            "unique_names": len({r["name"] for r in rows}),
            "reps": sorted({r.get("rep") for r in rows}),
            "models": sorted({r.get("model") for r in rows}),
            "overhead": sorted({r.get("overhead") for r in rows}),
            "llms_sha256": sorted({r.get("llms_sha256") for r in rows}),
            "no_card": sorted({bool(r.get("no_card")) for r in rows}),
            "commits": sorted({r.get("commit") for r in rows}),
            "errors": sum(1 for r in rows if r.get("error")),
            "retries": sum(
                rd.get("usage", {}).get("retries", 0) for r in rows for rd in r["rounds"]
            ),
        }
    name_sets = [{r["name"] for r in logs[arm]} for arm in ARM_ORDER]
    meta["same_problem_set"] = len({frozenset(s) for s in name_sets}) == 1
    meta["common_problems"] = len(set.intersection(*name_sets))
    return meta


def build_report(logs, resamples=10000, seed=0):
    stats = {arm: [session_stats(r) for r in logs[arm]] for arm in ARM_ORDER}
    arms = {arm: arm_metrics(stats[arm]) for arm in ARM_ORDER}
    per_rep = {}
    for arm in ("racket-nocard", "racket-card"):
        per_rep[arm] = {
            str(rep): arm_metrics([s for s in stats[arm] if s["rep"] == rep])
            for rep in sorted({s["rep"] for s in stats[arm]})
        }
    comparisons = {}
    for i, (a, b) in enumerate(PAIRS):
        comparisons[f"{a}_vs_{b}"] = {
            "usd_solved": ratio_bootstrap(stats[a], stats[b], "cost", resamples, seed + 4 * i + 1),
            "tokens_solved": ratio_bootstrap(
                stats[a], stats[b], "tokens", resamples, seed + 4 * i + 2
            ),
            "pass1_gap": gap_bootstrap(stats[a], stats[b], "first", resamples, seed + 4 * i + 3),
            "final_gap": gap_bootstrap(stats[a], stats[b], "solved", resamples, seed + 4 * i + 4),
        }
    return {
        "meta": _meta(logs),
        "arms": arms,
        "per_rep": per_rep,
        "comparisons": comparisons,
        "criterion": criterion(
            arms["aleph"], arms["racket-card"], comparisons["racket-card_vs_aleph"]["usd_solved"]
        ),
        "resamples": resamples,
        "seed": seed,
    }


def _pct(x):
    return f"{x * 100:.1f}%"


def _ratio_cell(r):
    return f"{r['ratio']:.3f} [{r['ci95'][0]:.3f}, {r['ci95'][1]:.3f}] ({r['delta_pct']:+.1f}%)"


def _gap_cell(g):
    return f"{g['gap_points']:+.1f} pts [{g['ci95_points'][0]:+.1f}, {g['ci95_points'][1]:+.1f}]"


def _counts(c):
    return ", ".join(f"{k}x{v}" for k, v in c.items())


def render_text(rep):
    lines = []
    lines.append("# E9 Racket control report (T-146)")
    lines.append("")
    lines.append(
        "## Arms (pooled reps 1-3, 156 problems each; source: the result logs)"
    )
    lines.append("")
    lines.append(
        "| arm | n | pass@1 | final | rounds (mean) | net input | output + reasoning "
        "| tokens/solved | list USD total | list USD/solved | wall |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for arm in ARM_ORDER:
        m = rep["arms"][arm]
        lines.append(
            f"| {arm} | {m['n']} | {m['pass1_count']}/{m['n']} ({_pct(m['pass1'])}) "
            f"| {m['final_pass']}/{m['n']} ({_pct(m['final'])}) "
            f"| {m['rounds']} ({m['rounds_mean']:.2f}) | {m['net']:,.0f} "
            f"| {m['out']:,.0f} + {m['reasoning']:,.0f} | {m['tokens_solved']:,.0f} "
            f"| ${m['cost_total']:.4f} | ${m['usd_solved']:.6f} | {m['wall_total']:,.1f} s |"
        )
    lines.append("")
    lines.append("Round distribution: " + "; ".join(
        f"{arm} {_counts(rep['arms'][arm]['round_counts'])}" for arm in ARM_ORDER
    ))
    lines.append("")
    lines.append("## Per rep (Racket arms; source: the result logs)")
    lines.append("")
    lines.append(
        "| arm | rep | n | pass@1 | final | rounds | net input | output + reasoning "
        "| tokens/solved | list USD total | list USD/solved | wall |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for arm in ("racket-nocard", "racket-card"):
        for r, m in rep["per_rep"][arm].items():
            lines.append(
                f"| {arm} | {r} | {m['n']} | {m['pass1_count']}/{m['n']} ({_pct(m['pass1'])}) "
                f"| {m['final_pass']}/{m['n']} ({_pct(m['final'])}) | {m['rounds']} "
                f"| {m['net']:,.0f} | {m['out']:,.0f} + {m['reasoning']:,.0f} "
                f"| {m['tokens_solved']:,.0f} | ${m['cost_total']:.4f} "
                f"| ${m['usd_solved']:.6f} | {m['wall_total']:,.1f} s |"
            )
    lines.append("")
    lines.append(
        "## Paired task bootstrap (156 problems x 3 reps kept together, "
        f"{rep['resamples']} resamples, seed {rep['seed']})"
    )
    lines.append("")
    lines.append(
        "| comparison (a vs b) | USD/solved ratio a/b | tokens/solved ratio a/b "
        "| pass@1 gap a - b | final gap a - b |"
    )
    lines.append("|---|---|---|---|---|")
    for name, c in rep["comparisons"].items():
        lines.append(
            f"| {name.replace('_vs_', ' vs ')} | {_ratio_cell(c['usd_solved'])} "
            f"| {_ratio_cell(c['tokens_solved'])} | {_gap_cell(c['pass1_gap'])} "
            f"| {_gap_cell(c['final_gap'])} |"
        )
    lines.append("")
    crit = rep["criterion"]
    lines.append("## E9 card criterion")
    lines.append("")
    lines.append(
        f"- Racket+card final - Aleph final: {crit['final_gap_points']:+.2f} pts "
        f"(within 3 points: {crit['within_3_points']})"
    )
    lines.append(
        f"- Racket+card/Aleph list USD per solved ratio 95% CI: "
        f"[{crit['usd_ratio_ci95'][0]:.3f}, {crit['usd_ratio_ci95'][1]:.3f}]; "
        f"upper bound <= 1.10: {crit['usd_not_higher_than_aleph']}"
    )
    lines.append(f"- Card carries the value: {crit['card_carries_value']}")
    lines.append(f"- Language carries the value: {crit['language_carries_value']}")
    lines.append(f"- Verdict: **{crit['verdict']}**")
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true", help="print one JSON object")
    ap.add_argument("--resamples", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--results", default=RESULTS)
    a = ap.parse_args(argv)
    rep = build_report(load_arms(a.results), a.resamples, a.seed)
    if a.json:
        print(json.dumps(rep, indent=2, sort_keys=True))
    else:
        print(render_text(rep))


if __name__ == "__main__":
    main()
