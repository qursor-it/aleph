#!/usr/bin/env python3
"""Diagnose the first-round failures of a HumanEval A/B log (T-096).

Replays the round-1 code of every failed session through the current
`aleph check --json` (raw and after `aleph fmt`), groups the errors by
diagnostic code, and compares them with the baseline failures on the same
problem sample.  A paired bootstrap over problems puts a 95% interval on the
pass@1 gap, so a sample of 30 problems cannot be read as a real difference
when the interval straddles zero.

Offline and standard library only: it runs the compiler, never the tests.
Pass/fail outcomes come from the recorded `first` field; hidden tests are not
read or executed.

usage:
  python3 diagnose_varB.py                       # varB vs baseline, sample30
  python3 diagnose_varB.py --json                # one JSON object
  ALEPH=/path/to/aleph python3 diagnose_varB.py   # pick the binary
  python3 test_diagnose_varB.py                   # offline tests
"""
import argparse
import collections
import json
import os
import random
import subprocess
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEFAULTS = {
    "varB": os.path.join(ROOT, "experiments", "results", "EXP-002-varB.jsonl"),
    "baseline": os.path.join(ROOT, "experiments", "results", "EXP-002-humaneval.jsonl"),
    "sample": os.path.join(ROOT, "experiments", "devprobe", "sample30.txt"),
}


def aleph_bin():
    return os.environ.get("ALEPH") or os.path.join(ROOT, "target", "debug", "aleph")


def load_log(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_sample(path):
    with open(path, encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def select(records, names, lang=None):
    return [r for r in records if r["name"] in names and (lang is None or r["lang"] == lang)]


def failed(records):
    return [r for r in records if r.get("first") != "pass"]


def error_codes(check_text):
    """Error diagnostic codes in a recorded `check` field (one JSON object per line)."""
    codes = []
    for line in check_text.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("severity") == "error" and d.get("code"):
            codes.append(d["code"])
    return codes


def has_multiline_doc(code):
    """True if a `doc "..."` string is left open at the end of its line."""
    for line in code.splitlines():
        s = line.strip()
        if s.startswith('doc "') and s.count('"') % 2 == 1:
            return True
    return False


def round1(rec):
    return rec["rounds"][0]


def _check(binary, code, workdir):
    path = os.path.join(workdir, "solution.aph")
    with open(path, "w", encoding="utf-8") as f:
        f.write(code)
    p = subprocess.run([binary, "check", "--json", path], capture_output=True, text=True, timeout=60)
    diags = []
    for line in p.stdout.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict):
            diags.append(d)
    if p.returncode != 0 and not any(d.get("severity") == "error" for d in diags):
        diags.append({"code": "CRASH", "severity": "error", "msg": "check failed without diagnostics"})
    return diags


def _fmt(binary, code, workdir):
    path = os.path.join(workdir, "solution.aph")
    with open(path, "w", encoding="utf-8") as f:
        f.write(code)
    p = subprocess.run([binary, "fmt", path], capture_output=True, text=True, timeout=60)
    return p.stdout if p.returncode == 0 else None


def replay(records, binary, workdir):
    """Replay the round-1 code of each record; codes from check raw and after fmt."""
    rows = []
    for r in records:
        code = round1(r).get("code") or ""
        diags = _check(binary, code, workdir)
        raw = [d["code"] for d in diags if d.get("severity") == "error"]
        canonical = _fmt(binary, code, workdir)
        fmt_codes = raw
        if canonical is not None:
            fmt_diags = _check(binary, canonical, workdir)
            fmt_codes = [d["code"] for d in fmt_diags if d.get("severity") == "error"]
        rows.append({
            "name": r["name"],
            "rep": r.get("rep"),
            "status": r.get("first"),
            "codes_raw": raw,
            "codes_fmt": fmt_codes,
            "fmt": canonical is not None,
            "multiline_doc": has_multiline_doc(code),
            "recorded_codes": error_codes(round1(r).get("check") or ""),
        })
    return rows


def group_first_code(rows):
    """Count sessions by their first error code after fmt; clean sessions as `clean`."""
    c = collections.Counter()
    for r in rows:
        c[r["codes_fmt"][0] if r["codes_fmt"] else "clean"] += 1
    return dict(sorted(c.items()))


def _pass_matrix(records):
    by = collections.defaultdict(list)
    for r in records:
        by[r["name"]].append(r.get("first") == "pass")
    return by


def paired_bootstrap(arm_a, arm_b, resamples=10000, seed=0):
    """Paired problem-level bootstrap of pass@1(a) - pass@1(b).

    Problems are resampled with replacement, keeping every repetition of a
    problem together, as `humaneval_ab.py metrics` does.
    """
    ma, mb = _pass_matrix(arm_a), _pass_matrix(arm_b)
    names = sorted(set(ma) & set(mb))

    def rate(m, sample):
        vals = [x for n in sample for x in m[n]]
        return sum(vals) / len(vals) if vals else 0.0

    point_a, point_b = rate(ma, names), rate(mb, names)
    rng = random.Random(seed)
    diffs = []
    for _ in range(resamples):
        sample = [rng.choice(names) for _ in names]
        diffs.append(rate(ma, sample) - rate(mb, sample))
    diffs.sort()

    def quantile(q):
        return diffs[min(len(diffs) - 1, int(q * len(diffs)))]

    return {
        "problems": len(names),
        "a": round(point_a, 4),
        "b": round(point_b, 4),
        "gap": round(point_a - point_b, 4),
        "ci95": [round(quantile(0.025), 4), round(quantile(0.975), 4)],
        "p_gap_ge_0": round(sum(d >= 0 for d in diffs) / len(diffs), 4),
        "resamples": resamples,
        "seed": seed,
    }


def per_problem_failures(arm_a, arm_b):
    """Problem -> first-round failure counts in each arm (only where they differ)."""
    ca, cb = collections.Counter(), collections.Counter()
    for r in arm_a:
        ca[r["name"]] += r.get("first") != "pass"
    for r in arm_b:
        cb[r["name"]] += r.get("first") != "pass"
    out = {}
    for name in sorted(set(ca) | set(cb)):
        if ca[name] != cb[name]:
            out[name] = {"varB": ca[name], "baseline": cb[name]}
    return out


def build(varB_path, baseline_path, sample_path, binary, resamples=10000, seed=0):
    names = set(load_sample(sample_path))
    var_b = select(load_log(varB_path), names)
    base_all = select(load_log(baseline_path), names)
    base = [r for r in base_all if r["lang"] == "aleph"]
    with tempfile.TemporaryDirectory() as workdir:
        var_b_rows = replay(failed(var_b), binary, workdir)
        base_rows = replay(failed(base), binary, workdir)
    return {
        "varB": os.path.basename(varB_path),
        "baseline": os.path.basename(baseline_path),
        "sessions": {"varB": len(var_b), "baseline": len(base)},
        "first": {
            "varB": dict(collections.Counter(r.get("first") for r in var_b)),
            "baseline": dict(collections.Counter(r.get("first") for r in base)),
        },
        "failures": {"varB": len(var_b_rows), "baseline": len(base_rows)},
        "codes": {"varB": group_first_code(var_b_rows), "baseline": group_first_code(base_rows)},
        "bootstrap": paired_bootstrap(var_b, base, resamples=resamples, seed=seed),
        "per_problem": per_problem_failures(var_b, base),
        "sessions_detail": {"varB": var_b_rows, "baseline": base_rows},
    }


def render(report):
    lines = []
    lines.append(f"varB {report['varB']}  baseline {report['baseline']}")
    lines.append(f"sessions varB {report['sessions']['varB']}  baseline {report['sessions']['baseline']}")
    for arm in ("varB", "baseline"):
        n = report["sessions"][arm]
        f = report["failures"][arm]
        lines.append(f"{arm:<9} first {report['first'][arm]}  failed {f}/{n}")
    lines.append("")
    lines.append(f"{'first code':<10} {'varB':>4} {'baseline':>8}")
    for code in sorted(set(report["codes"]["varB"]) | set(report["codes"]["baseline"])):
        lines.append(f"{code:<10} {report['codes']['varB'].get(code, 0):>4} {report['codes']['baseline'].get(code, 0):>8}")
    b = report["bootstrap"]
    lines.append("")
    lines.append(f"pass@1 varB {b['a']:.3f}  baseline {b['b']:.3f}  gap {b['gap']:+.3f}  "
                 f"95% CI [{b['ci95'][0]:+.3f}, {b['ci95'][1]:+.3f}]  p(gap>=0) {b['p_gap_ge_0']:.3f}")
    lines.append("")
    lines.append(f"{'problem':<40} {'varB':>5} {'baseline':>8}")
    for name, c in report["per_problem"].items():
        lines.append(f"{name:<40} {c['varB']:>5} {c['baseline']:>8}")
    lines.append("")
    for arm in ("varB", "baseline"):
        lines.append(f"== {arm} failed sessions")
        for r in report["sessions_detail"][arm]:
            flags = "multiline-doc" if r["multiline_doc"] else ""
            lines.append(f"{r['name']:<40} rep {r['rep']}  fmt {'ok' if r['fmt'] else 'no'}  "
                         f"raw {r['codes_raw']}  fmt {r['codes_fmt']}  {flags}")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--varB", default=DEFAULTS["varB"])
    ap.add_argument("--baseline", default=DEFAULTS["baseline"])
    ap.add_argument("--sample", default=DEFAULTS["sample"])
    ap.add_argument("--resamples", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    binary = aleph_bin()
    if not os.path.exists(binary):
        raise SystemExit(f"aleph binary not found: {binary} (set ALEPH)")
    report = build(a.varB, a.baseline, a.sample, binary, a.resamples, a.seed)
    print(json.dumps(report, indent=1, sort_keys=True) if a.json else render(report))


if __name__ == "__main__":
    main()
