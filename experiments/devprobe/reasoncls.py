"""Classify the reasoning text of recorded model sessions (T-090).

usage: python3 reasoncls.py LOG [--lang aleph|python|all] [--session NAME] [--json]

The log is a JSONL file as written by
`experiments/tools/harness/humaneval_ab.py` (one session per line, rounds with
a `reasoning_text` field).  Reasoning is split into non-blank lines; every
line gets every category whose marker matches (a line may match several).
For a clean table each line is then assigned to exactly one *primary*
category, the first match in this specificity order:

    python-draft > spec-lookup > syntax > examples > problem

and unmatched lines are `other`.  Primary shares sum to 100%; multi-label
`matched` shares overlap and may sum to more.

Categories (from the T-090 task):
  python-draft  a Python code block, or `def`/`return`/`assert` code lines
  syntax        prefix notation, arity, parsing, parentheses, indentation
  spec-lookup   looking up a builtin, its name or signature in the spec
  examples      working out an `ex` line
  problem       the task itself (algorithm, inputs, outputs)

The markers are keyword heuristics, not a parser: they are deterministic and
cheap, and the report in `reasoning.md` checks them by hand on ten sessions.
"""
import argparse
import json
import re
import statistics

CATEGORIES = ["python-draft", "spec-lookup", "syntax", "examples", "problem"]
ORDER = CATEGORIES  # primary assignment order, most specific first


def _c(*patterns):
    return [re.compile(p, re.IGNORECASE) for p in patterns]


PATTERNS = {
    "python-draft": _c(
        r"```\s*(?:python|py)\b",
        r"^\s*def\s+\w+\s*\(",
        r"^\s*return\b",
        r"^\s*assert\b",
    ),
    "syntax": _c(
        r"\bprefix\b",
        r"\barity\b",
        r"\bpars(?:e|es|ed|ing)\b",
        r"\bparenthes",
        r"\bparens?\b",
        r"\bindent",
        r"\binfix\b",
        r"\bsyntax\b",
        r"\bgrammar\b",
        r"\bexpression\b",
        r"\barguments?\b",
        r"\boperator\b",
        r"\bbody\b",
        r"\bwhitespace\b",
        r"\bseparat(?:e|or)\b",
        r"no parentheses",
        r"\baleph block\b",
        r"\bcomma\b",
        r"\btoken\b",
    ),
    "spec-lookup": _c(
        r"\bbuilt-?ins?\b",
        r"\bllms\.txt\b",
        r"aleph spec",
        r"\bthe spec\b",
        r"\bdoes aleph have\b",
        r"\bis there a\b",
        r"\bno (?:such )?(?:built-?in|function)\b",
        r"\bavailable (?:built-?in|function)",
        r"\bprimitive\b",
        r"\bsignature of\b",
        r"\bthe signature\b",
        r"\b(?:built-?in|function) signature\b",
    ),
    "examples": _c(
        r"\bex\b",
        r"\bexamples?\b",
        r"\bexpected\b",
        r"\bhidden\b",
        r"\btest case",
        r"\bassert\b",
    ),
    "problem": _c(
        r"\btask\b",
        r"\bimplement",
        r"\balgorithm",
        r"\bcompute",
        r"\bcalculate",
        r"\bsolution\b",
        r"\bapproach\b",
        r"\bwe need\b",
        r"\bthe function\b",
        r"\breturn the\b",
        r"\bloop\b",
        r"\brecurs",
        r"\bedge case",
        r"\binput\b",
        r"\boutput\b",
    ),
}


def labels(line):
    """Every category that applies to one line, in ORDER."""
    return [k for k in ORDER if any(p.search(line) for p in PATTERNS[k])]


def reasoning_text(session):
    """Join the reasoning text of every round of a session."""
    return "\n".join(r.get("reasoning_text") or "" for r in session.get("rounds", []))


def classify_text(text):
    """Classify one reasoning text.

    Returns a dict with `total` (non-blank characters), `tags` (every category
    that applies anywhere), `matched` (chars per category, overlaps allowed)
    and `primary` (chars per category with the ORDER priority, plus `other`).
    """
    lines = [line for line in text.split("\n") if line.strip()]
    total = sum(len(line) for line in lines)
    tags = set()
    matched = {k: 0 for k in ORDER}
    primary = {k: 0 for k in ORDER + ["other"]}
    for line in lines:
        hits = labels(line)
        tags.update(hits)
        for k in hits:
            matched[k] += len(line)
        primary[hits[0] if hits else "other"] += len(line)
    return {
        "total": total,
        "tags": sorted(tags),
        "matched": matched,
        "primary": primary,
    }


def classify_session(session):
    result = classify_text(reasoning_text(session))
    result["name"] = session.get("name")
    result["lang"] = session.get("lang")
    result["rounds"] = len(session.get("rounds", []))
    return result


def load(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def aggregate(sessions, lang):
    """Aggregate classified sessions of one language.

    `primary_share` is summed over all characters; `median_share` is the
    median of the per-session primary share (sessions with no reasoning text
    are skipped); `matched_share` allows overlapping categories.
    """
    sessions = [s for s in sessions if s.get("lang") == lang]
    total = 0
    tagged = {k: 0 for k in ORDER}
    primary = {k: 0 for k in ORDER + ["other"]}
    matched = {k: 0 for k in ORDER}
    per_session = {k: [] for k in ORDER + ["other"]}
    for session in sessions:
        c = classify_text(reasoning_text(session))
        total += c["total"]
        for k in c["tags"]:
            tagged[k] += 1
        for k in ORDER:
            primary[k] += c["primary"][k]
            matched[k] += c["matched"][k]
        primary["other"] += c["primary"]["other"]
        if c["total"]:
            for k in ORDER + ["other"]:
                per_session[k].append(100 * c["primary"][k] / c["total"])
    rows = []
    for k in ORDER + ["other"]:
        rows.append({
            "category": k,
            "sessions": tagged.get(k, 0),
            "primary_share": 100 * primary[k] / total if total else 0.0,
            "median_share": statistics.median(per_session[k]) if per_session[k] else 0.0,
            "matched_share": 100 * matched.get(k, 0) / total if total else 0.0,
        })
    return {
        "lang": lang,
        "sessions": len(sessions),
        "chars": total,
        "rows": rows,
    }


def table(agg):
    lines = [
        f"{agg['lang']}: {agg['sessions']} sessions, {agg['chars']} reasoning chars",
        f"{'category':12} {'tagged':>7} {'primary%':>9} {'median%':>8} {'matched%':>9}",
    ]
    for row in agg["rows"]:
        lines.append(
            f"{row['category']:12} {row['sessions']:7} "
            f"{row['primary_share']:8.1f}% {row['median_share']:7.1f}% "
            f"{row['matched_share']:8.1f}%"
        )
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("log")
    ap.add_argument("--lang", default="aleph", choices=["aleph", "python", "all"])
    ap.add_argument("--session", action="append", default=[], metavar="NAME",
                    help="print one session's tags and shares (repeatable)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    sessions = load(args.log)

    if args.session:
        wanted = set(args.session)
        for session in sessions:
            if session.get("name") not in wanted:
                continue
            c = classify_session(session)
            if args.json:
                print(json.dumps(c, sort_keys=True))
                continue
            total = c["total"] or 1
            print(f"{c['name']} [{c['lang']}] rounds={c['rounds']} chars={c['total']}")
            print(f"  tags: {' '.join(c['tags']) or '-'}")
            print("  primary: " + " ".join(
                f"{k}={100 * v / total:.1f}%" for k, v in c["primary"].items() if v
            ))
        return 0

    langs = ["aleph", "python"] if args.lang == "all" else [args.lang]
    aggs = [aggregate(sessions, lang) for lang in langs]
    if args.json:
        print(json.dumps(aggs, indent=2))
    else:
        print("\n\n".join(table(a) for a in aggs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
