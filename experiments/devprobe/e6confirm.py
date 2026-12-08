#!/usr/bin/env python3
"""E6 confirmation report on the four 156-problem logs (T-131).

Reads the four arms of the E6 confirmation (T-125/T-128/T-129/T-130), one
session per HumanEval problem per arm (batch 10 or fresh, Aleph or Python),
and reports per-arm pass rates, billed cost and tokens per solved problem,
the batch-vs-fresh ratios with a paired bootstrap over problems (10,000
resamples, in USD and in net tokens), the Aleph/Python ratio per solved,
reasoning by conversation position 1-10, and the E6 card's abandon rule.

Conventions, the same as the T-123/T-125 reports:
- net input = input + cache_read + cache_write - overhead * steps, summed
  over a session's rounds; overhead is the log's calibration value (8623).
- tokens/solved = (net input + output + reasoning) / final passes.
- USD/solved = sum of the rounds' recorded `usage.cost` / final passes;
  the recorded cost is checked against the card's prices (cached input
  0.003, new input 0.15, output and reasoning 0.60 USD/M).
- median reasoning is per session, summed over its rounds.
- the paired bootstrap resamples the 156 problems with replacement and
  keeps all records of a problem together; the ratio is recomputed from the
  resampled totals on every draw.

Offline and standard library only.

usage:
  python3 e6confirm.py                 # markdown report on stdout
  python3 e6confirm.py --json          # one JSON object
  python3 e6confirm.py --resamples 200 --seed 0
  python3 test_e6confirm.py            # offline tests
"""
import argparse
import json
import os
import random
import statistics

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RESULTS = os.path.join(ROOT, "experiments", "results")
ARMS = {
    "aleph-batch": "EXP-002-e6-156-aleph-batch.jsonl",
    "aleph-fresh": "EXP-002-e6-156-aleph-fresh.jsonl",
    "python-batch": "EXP-002-e6-156-python-batch.jsonl",
    "python-fresh": "EXP-002-e6-156-python-fresh.jsonl",
}
LANG_ORDER = ("aleph", "python")
MODE_ORDER = ("batch", "fresh")
PRICES = {"new_in": 0.15, "cached_in": 0.003, "out": 0.60}  # USD per million tokens


def load_log(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def session_stats(rec, overhead=None):
    """One session's solved flags and summed usage, overhead removed per call."""
    if overhead is None:
        overhead = rec.get("overhead", 0)
    net = out = reas = cost = wall = 0.0
    for rd in rec["rounds"]:
        u = rd["usage"]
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
        "solved": rec["final"] == "pass",
        "first": rec["first"] == "pass",
        "rounds": len(rec["rounds"]),
        "net": net,
        "out": out,
        "reasoning": reas,
        "tokens": net + out + reas,
        "cost": cost,
        "wall": wall,
        "position": rec.get("position"),
    }


def arm_metrics(stats):
    n = len(stats)
    final = sum(1 for s in stats if s["solved"])
    tokens = sum(s["tokens"] for s in stats)
    cost = sum(s["cost"] for s in stats)
    return {
        "n": n,
        "pass1": sum(1 for s in stats if s["first"]) / n,
        "pass1_count": sum(1 for s in stats if s["first"]),
        "final": final / n,
        "final_pass": final,
        "rounds": sum(s["rounds"] for s in stats) / n,
        "median_reasoning": statistics.median(s["reasoning"] for s in stats),
        "tokens_total": tokens,
        "tokens_solved": tokens / max(final, 1),
        "cost_total": cost,
        "usd_solved": cost / max(final, 1),
        "median_wall": statistics.median(s["wall"] for s in stats),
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
        "a_per_solved": round(ta / max(sa, 1), 4),
        "b_per_solved": round(tb / max(sb, 1), 4),
        "ratio": round(point, 4),
        "delta_pct": round((point - 1) * 100, 2),
        "ci95": [round(_quantile(vals, 0.025), 4), round(_quantile(vals, 0.975), 4)],
        "resamples": resamples,
        "seed": seed,
    }


def gap_bootstrap(arm_a, arm_b, key, resamples=10000, seed=0):
    """Difference a - b of a per-session rate (key `first` or `solved`)."""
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


def median_reasoning_ratio(arm_a, arm_b, resamples=10000, seed=0):
    """Ratio of median session reasoning (a/b), paired by resampling problems."""
    ma, mb = by_name(arm_a), by_name(arm_b)
    names = sorted(set(ma) & set(mb))
    if not names:
        raise SystemExit("no problems in common between the two arms")

    def med(m, sample):
        rows = [x for n in sample for x in m[n]]
        return statistics.median(x["reasoning"] for x in rows)

    point_a, point_b = med(ma, names), med(mb, names)
    if point_b == 0:
        raise SystemExit("fresh-arm median reasoning is zero: ratio undefined")
    rng = random.Random(seed)
    vals = []
    for _ in range(resamples):
        sample = [rng.choice(names) for _ in names]
        vals.append(med(ma, sample) / med(mb, sample))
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


def position_table(batch, fresh):
    """Median reasoning at conversation positions 1..N, raw and vs the same problem fresh."""
    fresh_by_name = {}
    for s in fresh:
        fresh_by_name.setdefault(s["name"], []).append(s["reasoning"])
    fresh_median = {n: statistics.median(v) for n, v in fresh_by_name.items()}
    rows = []
    positions = sorted({s["position"] for s in batch if s["position"] is not None})
    for p in positions:
        sel = [s for s in batch if s["position"] == p]
        ratios = []
        for s in sel:
            base = fresh_median.get(s["name"])
            if base:
                ratios.append(s["reasoning"] / base)
        rows.append(
            {
                "position": p + 1,
                "n": len(sel),
                "median_reasoning": statistics.median(s["reasoning"] for s in sel),
                "n_ratio": len(ratios),
                "median_ratio_to_fresh": statistics.median(ratios) if ratios else None,
            }
        )
    return rows


def abandon_rule(batch_metrics, fresh_metrics):
    """E6 card: abandon if USD/solved falls less than 15% or final loses >3 points."""
    usd_ratio = batch_metrics["usd_solved"] / fresh_metrics["usd_solved"]
    final_gap_points = (batch_metrics["final"] - fresh_metrics["final"]) * 100
    cost_ok = usd_ratio <= 0.85
    final_ok = final_gap_points >= -3.0
    return {
        "usd_ratio": round(usd_ratio, 4),
        "usd_delta_pct": round((usd_ratio - 1) * 100, 2),
        "final_gap_points": round(final_gap_points, 2),
        "cost_ok": bool(cost_ok),
        "final_ok": bool(final_ok),
        "fires": bool(not (cost_ok and final_ok)),
    }


def cost_mismatches(records):
    """Rounds whose recorded cost differs from the card's prices by > 1e-9 USD."""
    bad = 0
    for rec in records:
        for rd in rec["rounds"]:
            u = rd["usage"]
            calc = (
                (u.get("input", 0) + u.get("cache_write", 0)) * PRICES["new_in"]
                + u.get("cache_read", 0) * PRICES["cached_in"]
                + (u.get("output", 0) + u.get("reasoning", 0)) * PRICES["out"]
            ) / 1e6
            if abs(calc - u.get("cost", 0.0)) > 1e-9:
                bad += 1
    return bad


def _meta(logs):
    names = {k: [r["name"] for r in v] for k, v in logs.items()}
    return {
        "n": len(next(iter(logs.values()))),
        "unique_names": {k: len(set(v)) for k, v in names.items()},
        "same_names": len({frozenset(v) for v in names.values()}) == 1,
        "overhead": sorted({r.get("overhead") for v in logs.values() for r in v}),
        "llms_sha256": sorted(
            {r.get("llms_sha256") for v in logs.values() for r in v if r.get("llms_sha256")}
        ),
        "commits": sorted({r.get("commit") for v in logs.values() for r in v if r.get("commit")}),
        "models": sorted({r.get("model") for v in logs.values() for r in v if r.get("model")}),
        "errors": {k: sum(1 for r in v if r.get("error")) for k, v in logs.items()},
        "batch": {k: sorted({r.get("batch") for r in v}) for k, v in logs.items()},
    }


def build_report(logs, resamples=10000, seed=0):
    """Everything the T-131 report needs, from dicts of arm name -> records."""
    missing = set(ARMS) - set(logs)
    if missing:
        raise SystemExit("missing arms: " + ", ".join(sorted(missing)))
    stats = {arm: [session_stats(r) for r in logs[arm]] for arm in ARMS}
    arms = {arm: arm_metrics(stats[arm]) for arm in ARMS}

    comparisons = {}
    for lang in LANG_ORDER:
        a, b = stats[f"{lang}-batch"], stats[f"{lang}-fresh"]
        comparisons[lang] = {
            "tokens_solved": ratio_bootstrap(a, b, "tokens", resamples, seed + 1),
            "usd_solved": ratio_bootstrap(a, b, "cost", resamples, seed + 2),
            "median_reasoning": median_reasoning_ratio(a, b, resamples, seed + 3),
            "pass1_gap": gap_bootstrap(a, b, "first", resamples, seed + 4),
            "final_gap": gap_bootstrap(a, b, "solved", resamples, seed + 5),
        }

    aleph_python = {}
    for mode in MODE_ORDER:
        a, b = stats[f"aleph-{mode}"], stats[f"python-{mode}"]
        aleph_python[mode] = {
            "tokens_solved": ratio_bootstrap(a, b, "tokens", resamples, seed + 6),
            "usd_solved": ratio_bootstrap(a, b, "cost", resamples, seed + 7),
            "pass1_gap": gap_bootstrap(a, b, "first", resamples, seed + 8),
            "final_gap": gap_bootstrap(a, b, "solved", resamples, seed + 9),
        }

    positions = {
        lang: position_table(stats[f"{lang}-batch"], stats[f"{lang}-fresh"]) for lang in LANG_ORDER
    }
    mismatches = sum(cost_mismatches(logs[arm]) for arm in ARMS)
    return {
        "meta": _meta(logs),
        "arms": arms,
        "comparisons": comparisons,
        "aleph_python": aleph_python,
        "positions": positions,
        "abandon": abandon_rule(arms["aleph-batch"], arms["aleph-fresh"]),
        "cost_check": {"mismatches": mismatches, "prices": PRICES},
        "resamples": resamples,
        "seed": seed,
    }


def _num(x, nd=0):
    if nd == 0:
        return f"{x:,.0f}"
    return f"{x:,.{nd}f}"


def _reasoning(x):
    return f"{int(x):,}" if float(x).is_integer() else f"{x:,.1f}"


def _ratio_cell(r, nd=3):
    return f"{r['ratio']:.{nd}f} [{r['ci95'][0]:.{nd}f}, {r['ci95'][1]:.{nd}f}] ({r['delta_pct']:+.1f}%)"


def _gap_cell(g):
    return f"{g['gap_points']:+.1f} pts [{g['ci95_points'][0]:+.1f}, {g['ci95_points'][1]:+.1f}]"


def render_text(rep):
    m = rep["meta"]
    out = ["# E6 confirmation, 156 problems (T-131)", ""]
    out.append("## Logs")
    out.append("")
    out.append(f"- arms: {len(rep['arms'])}, n per arm {m['n']}, unique names {m['unique_names']}")
    out.append(f"- same problems in every arm: {m['same_names']}")
    out.append(f"- overhead: {m['overhead']}, llms sha256: {m['llms_sha256']}")
    out.append(f"- commits: {', '.join(m['commits'])}")
    out.append(f"- models: {', '.join(m['models'])}")
    out.append(f"- error sessions: {m['errors']}, batch sizes: {m['batch']}")
    out.append("")
    out.append("## Per arm")
    out.append("")
    out.append(
        "| arm | n | pass@1 | final | rounds/session | median reasoning | tokens/solved | USD/solved | total USD | median wall |"
    )
    out.append("|---|---|---|---|---|---|---|---|---|---|")
    for arm in ARMS:
        a = rep["arms"][arm]
        out.append(
            f"| {arm} | {a['n']} | {a['pass1_count']}/{a['n']} = {a['pass1'] * 100:.1f}% "
            f"| {a['final_pass']}/{a['n']} = {a['final'] * 100:.1f}% | {a['rounds']:.3f} "
            f"| {_reasoning(a['median_reasoning'])} | {_num(a['tokens_solved'])} "
            f"| {a['usd_solved']:.4f} | {a['cost_total']:.4f} | {a['median_wall']:,.1f} s |"
        )
    out.append("")
    out.append(f"## Batch vs fresh (paired over {rep['comparisons']['aleph']['tokens_solved']['problems']} problems, {rep['resamples']} resamples)")
    out.append("")
    out.append("Ratio < 1 means batch lower than fresh. Tokens are net input + output + reasoning.")
    out.append("")
    out.append("| language | tokens/solved ratio [CI] | USD/solved ratio [CI] | median reasoning ratio [CI] | pass@1 gap | final gap |")
    out.append("|---|---|---|---|---|---|")
    for lang in LANG_ORDER:
        c = rep["comparisons"][lang]
        out.append(
            f"| {lang} | {_ratio_cell(c['tokens_solved'])} | {_ratio_cell(c['usd_solved'])} "
            f"| {_ratio_cell(c['median_reasoning'])} | {_gap_cell(c['pass1_gap'])} | {_gap_cell(c['final_gap'])} |"
        )
    out.append("")
    out.append("## Aleph / Python per solved")
    out.append("")
    out.append("| mode | tokens/solved ratio [CI] | USD/solved ratio [CI] | pass@1 gap (aleph-python) | final gap |")
    out.append("|---|---|---|---|---|")
    for mode in MODE_ORDER:
        r = rep["aleph_python"][mode]
        out.append(
            f"| {mode} | {_ratio_cell(r['tokens_solved'])} | {_ratio_cell(r['usd_solved'])} "
            f"| {_gap_cell(r['pass1_gap'])} | {_gap_cell(r['final_gap'])} |"
        )
    out.append("")
    out.append("## Reasoning by conversation position")
    out.append("")
    out.append("Ratio to fresh is the same-problem fresh session's reasoning, median over positions.")
    out.append("")
    out.append("| position | aleph n | aleph median | aleph / fresh | python n | python median | python / fresh |")
    out.append("|---|---|---|---|---|---|---|")
    rows_a = rep["positions"]["aleph"]
    rows_p = rep["positions"]["python"]
    for ra, rp in zip(rows_a, rows_p):
        def frac(row):
            if row["median_ratio_to_fresh"] is None:
                return "n/a"
            return f"{row['median_ratio_to_fresh']:.2f} (n={row['n_ratio']})"

        out.append(
            f"| {ra['position']} | {ra['n']} | {_reasoning(ra['median_reasoning'])} | {frac(ra)} "
            f"| {rp['n']} | {_reasoning(rp['median_reasoning'])} | {frac(rp)} |"
        )
    out.append("")
    out.append("## Abandon rule (E6 card)")
    out.append("")
    ab = rep["abandon"]
    out.append(
        f"- Aleph USD/solved batch vs fresh: ratio {ab['usd_ratio']:.3f} ({ab['usd_delta_pct']:+.1f}%); "
        f"needs <= 0.85: {'ok' if ab['cost_ok'] else 'NOT met'}"
    )
    out.append(
        f"- final pass gap: {ab['final_gap_points']:+.1f} points; loses at most 3: "
        f"{'ok' if ab['final_ok'] else 'NOT met'}"
    )
    out.append(f"- rule fires: {ab['fires']}")
    out.append("")
    out.append("## Cost check")
    out.append("")
    out.append(
        f"- rounds whose recorded cost differs from the card prices by >1e-9 USD: "
        f"{rep['cost_check']['mismatches']} (prices {rep['cost_check']['prices']})"
    )
    return "\n".join(out) + "\n"


def report_from_files(resamples=10000, seed=0):
    logs = {arm: load_log(os.path.join(RESULTS, name)) for arm, name in ARMS.items()}
    return build_report(logs, resamples=resamples, seed=seed)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--json", action="store_true", help="one JSON object instead of markdown")
    p.add_argument("--resamples", type=int, default=10000)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args(argv)
    rep = report_from_files(resamples=a.resamples, seed=a.seed)
    if a.json:
        print(json.dumps(rep, indent=1, sort_keys=True))
    else:
        print(render_text(rep), end="")


if __name__ == "__main__":
    main()
