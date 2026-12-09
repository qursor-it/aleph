#!/usr/bin/env python3
"""T-119 report: H5.4 feedback ablation, Aleph bare vs full, with the Python control.

H5.4 (EXP-005): with `--feedback bare` final pass in Aleph falls by at least 5
points against full diagnostics; Python gets the same ablation, so the effect
is Aleph-specific only if the Aleph drop is larger. This report measures both
drops and their difference-in-differences (DiD), paired by problem.

Logs (first record per (name, rep), as T-109/T-112):

- Aleph full: EXP-002-full-base-r{1,2,3}.jsonl (T-107/T-109/T-111, plain
  llms.txt, full diagnostics, T-102 compiler).
- Aleph bare: EXP-005-bare-aleph-r{1,2,3}.jsonl (T-118, --feedback bare).
- Python full, primary: EXP-002-humaneval.jsonl, python records (the only
  three-rep full-feedback Python log; first phase, 3 Dec window).
- Python bare: EXP-005-bare-python-r{1,2,3}.jsonl (T-119).
- Python full, matched window: EXP-002-e6-156-python-fresh.jsonl (T-130,
  rep 1, current card and harness, same --batch 1 and --overhead 8623).

The primary table aggregates the three reps per problem (final-pass rate
0..1), keeps all reps of a problem together, and resamples the 156 problems
with replacement (10,000 resamples, seed 0) to get the 95% interval of every
drop and of the DiD, in points. The matched-window table does the same on rep
1 alone. Pass rates only: token counts are not comparable across windows.

Offline and standard library only.

usage:
  python3 h54did.py                 # markdown report on stdout
  python3 h54did.py --json          # one JSON object
  python3 h54did.py --resamples 200 --seed 0
  python3 test_h54did.py            # offline tests
"""
import argparse
import json
import os
import random

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RESULTS = os.path.join(ROOT, "experiments", "results")
REPS = (1, 2, 3)
ALEPH_FULL = [f"EXP-002-full-base-r{rep}.jsonl" for rep in REPS]
ALEPH_BARE = [f"EXP-005-bare-aleph-r{rep}.jsonl" for rep in REPS]
PYTHON_FULL = "EXP-002-humaneval.jsonl"
PYTHON_FULL_MATCHED = "EXP-002-e6-156-python-fresh.jsonl"
PYTHON_BARE = [f"EXP-005-bare-python-r{rep}.jsonl" for rep in REPS]


def load_log(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def first_per_key(records):
    """The first record in file order for every (name, rep), insertion-ordered."""
    first = {}
    for rec in records:
        first.setdefault((rec["name"], rec["rep"]), rec)
    return first


def arm(records, lang, rep=None):
    """Integrity notes and per-problem final-pass rates for one language."""
    picked = [r for r in records if r["lang"] == lang and (rep is None or r["rep"] == rep)]
    first = first_per_key(picked)
    per_name = {}
    for (name, _), rec in first.items():
        per_name.setdefault(name, []).append(1.0 if rec["final"] == "pass" else 0.0)
    rates = {name: sum(vals) / len(vals) for name, vals in per_name.items()}
    sessions = len(first)
    solved = sum(1 for rec in first.values() if rec["final"] == "pass")
    return {
        "lang": lang,
        "rep": rep,
        "records": len(picked),
        "sessions": sessions,
        "duplicate_keys": len(picked) - sessions,
        "problems": len(rates),
        "final_pass": solved,
        "final": solved / sessions if sessions else None,
        "errors": [{"name": rec["name"], "rep": rec["rep"], "error": rec["error"]}
                   for rec in first.values() if rec.get("error")],
    }, rates


def _quantile(vals, q):
    return vals[min(len(vals) - 1, int(q * len(vals)))]


def _mean(rates, sample):
    return sum(rates[name] for name in sample) / len(sample)


def did(aleph_full, aleph_bare, python_full, python_bare, resamples=10000, seed=0):
    """Drops (full - bare, in points) and their difference, paired by problem."""
    names = sorted(set(aleph_full) & set(aleph_bare) & set(python_full) & set(python_bare))
    if not names:
        raise SystemExit("no problems in common between the four arms")
    point = {
        "aleph_drop": _mean(aleph_full, names) - _mean(aleph_bare, names),
        "python_drop": _mean(python_full, names) - _mean(python_bare, names),
    }
    point["did"] = point["aleph_drop"] - point["python_drop"]
    rng = random.Random(seed)
    aleph_draws, python_draws, did_draws = [], [], []
    for _ in range(resamples):
        sample = [rng.choice(names) for _ in names]
        a = _mean(aleph_full, sample) - _mean(aleph_bare, sample)
        p = _mean(python_full, sample) - _mean(python_bare, sample)
        aleph_draws.append(a)
        python_draws.append(p)
        did_draws.append(a - p)
    aleph_draws.sort()
    python_draws.sort()
    did_draws.sort()

    def summary(value, draws):
        return {
            "points": round(value * 100, 2),
            "ci95_points": [round(_quantile(draws, 0.025) * 100, 2),
                            round(_quantile(draws, 0.975) * 100, 2)],
        }

    return {
        "problems": len(names),
        "resamples": resamples,
        "seed": seed,
        "aleph_drop": summary(point["aleph_drop"], aleph_draws),
        "python_drop": summary(point["python_drop"], python_draws),
        "did": summary(point["did"], did_draws),
    }


def pool(rates_by_rep):
    """Per-problem mean final-pass rate over the reps present."""
    out = {}
    for rates in rates_by_rep.values():
        for name, value in rates.items():
            out.setdefault(name, []).append(value)
    return {name: sum(vals) / len(vals) for name, vals in out.items()}


def build_report(resamples=10000, seed=0, results_dir=RESULTS):
    def path(name):
        return os.path.join(results_dir, name)

    notes = []
    aleph_full, aleph_bare, python_bare = {}, {}, {}
    for rep, (fname, bname) in enumerate(zip(ALEPH_FULL, ALEPH_BARE), start=1):
        fnotes, aleph_full[rep] = arm(load_log(path(fname)), "aleph", rep)
        bnotes, aleph_bare[rep] = arm(load_log(path(bname)), "aleph", rep)
        notes += [{"arm": "aleph full", **fnotes}, {"arm": "aleph bare", **bnotes}]
    for rep, bname in enumerate(PYTHON_BARE, start=1):
        bnotes, python_bare[rep] = arm(load_log(path(bname)), "python", rep)
        notes.append({"arm": "python bare", **bnotes})
    pfull_notes, python_full = arm(load_log(path(PYTHON_FULL)), "python")
    notes.append({"arm": "python full (primary)", **pfull_notes})
    mfull_notes, python_full_matched = arm(load_log(path(PYTHON_FULL_MATCHED)), "python", 1)
    notes.append({"arm": "python full (matched rep 1)", **mfull_notes})

    return {
        "integrity": notes,
        "pooled": {
            "aleph_full": _pooled_summary(aleph_full),
            "aleph_bare": _pooled_summary(aleph_bare),
            "python_full": {"problems": pfull_notes["problems"],
                            "sessions": pfull_notes["sessions"],
                            "final_pass": pfull_notes["final_pass"],
                            "final": pfull_notes["final"]},
            "python_bare": _pooled_summary(python_bare),
        },
        "primary": did(pool(aleph_full), pool(aleph_bare), python_full, pool(python_bare),
                       resamples, seed),
        "matched_rep1": did(aleph_full[1], aleph_bare[1], python_full_matched, python_bare[1],
                            resamples, seed),
    }


def _pooled_summary(rates_by_rep):
    out = {}
    for rates in rates_by_rep.values():
        for name, value in rates.items():
            out.setdefault(name, []).append(value)
    sessions = sum(len(vals) for vals in out.values())
    solved = sum(sum(vals) for vals in out.values())
    return {"problems": len(out), "sessions": sessions,
            "final_pass": int(round(solved)), "final": solved / sessions if sessions else None}


def _num(value, digits=1):
    return "n/a" if value is None else f"{value:.{digits}f}"


def format_report(report):
    lines = ["# H5.4 feedback ablation report (T-119)", ""]
    for note in report["integrity"]:
        lines.append(
            f"- {note['arm']} rep {note['rep'] if note['rep'] is not None else 'all'}: "
            f"{note['records']} records, {note['sessions']} sessions, "
            f"{note['duplicate_keys']} duplicate keys (first kept), "
            f"{note['final_pass']}/{note['sessions']} final pass"
        )
    lines += ["", "## Pooled final pass (reps 1-3)", "",
              "| arm | sessions | final |", "|---|---|---|"]
    for key, label in (("aleph_full", "aleph full"), ("aleph_bare", "aleph bare"),
                       ("python_full", "python full (primary, 3 reps)"),
                       ("python_bare", "python bare")):
        m = report["pooled"][key]
        lines.append(f"| {label} | {m['sessions']} | {m['final_pass']}/{m['sessions']} "
                     f"({_num(100 * m['final'])}%) |")
    for title, key in (
            ("Primary: reps 1-3, Python full = EXP-002-humaneval", "primary"),
            ("Matched window: rep 1, Python full = EXP-002-e6-156-python-fresh",
             "matched_rep1")):
        d = report[key]
        lines += ["", f"## {title}", "",
                  "| quantity | points | 95% CI |", "|---|---|---|",
                  f"| Aleph final drop (full - bare) | {d['aleph_drop']['points']} | "
                  f"[{d['aleph_drop']['ci95_points'][0]}, {d['aleph_drop']['ci95_points'][1]}] |",
                  f"| Python final drop (full - bare) | {d['python_drop']['points']} | "
                  f"[{d['python_drop']['ci95_points'][0]}, {d['python_drop']['ci95_points'][1]}] |",
                  f"| difference-in-differences (Aleph - Python) | {d['did']['points']} | "
                  f"[{d['did']['ci95_points'][0]}, {d['did']['ci95_points'][1]}] |",
                  "", f"problems {d['problems']}, resamples {d['resamples']}, seed {d['seed']}"]
    errors = [e for note in report["integrity"] for e in note["errors"]]
    if errors:
        lines.append("")
        for e in errors:
            lines.append(f"error session {e['name']} rep {e['rep']}: {e['error']}")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--json", action="store_true")
    p.add_argument("--resamples", type=int, default=10000)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args(argv)
    report = build_report(a.resamples, a.seed)
    if a.json:
        print(json.dumps(report, indent=1))
    else:
        print(format_report(report))


if __name__ == "__main__":
    main()
