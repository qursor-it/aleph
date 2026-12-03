"""Break the syntax reasoning down by the construct it is about (T-100).

usage: python3 syntaxcost.py LOG [LOG ...] [--lang aleph|python|all]
                      [--json] [--quotes N]

The logs are JSONL files as written by
`experiments/tools/harness/humaneval_ab.py`.  A *syntax passage* is any
non-blank reasoning line that `reasoncls.labels` tags `syntax` (the same
keyword heuristic used in `reasoning.md`; a line may also carry other tags).
Each such line is then labelled with the language construct it talks about:

    nested-call-arity  prefix calls, arity, nesting, parentheses, parsing,
                       application, arguments, precedence, associativity
    let                the `let` binding form
    if                 the `if` form, guard lines, branches
    lam                `lam` / lambda binders
    list               list literals, `[...]`, brackets, `empty T`
    operators          `+ - < ==` and the other infix-looking symbols,
                       plus "operator"/"infix"/"precedence" = code talk
    type               type annotations on parameters and returns (`n:i64`,
                       `->`), function headers
    blocks             indentation, blocks, whitespace, newlines, columns

Like `reasoncls.py` this is keyword matching, not a parser: it is
deterministic and cheap, and the report quotes real lines so the reader can
check it by hand.  `matched` counts every construct a line mentions (overlaps
allowed) and is ranked first because that is the "what is this about"
question; `primary` assigns each line once in CONSTRUCTS order (most specific
grammar construct first) so the shares sum to 100%.

`--quotes N` prints up to N short example lines per construct, one line each,
truncated, for the report.  Tested offline in `test_syntaxcost.py`.
"""
import argparse
import json
import re
import statistics

import reasoncls

CONSTRUCTS = [
    "nested-call-arity",
    "let",
    "if",
    "lam",
    "list",
    "operators",
    "type",
    "blocks",
]


def _c(*patterns):
    return [re.compile(p, re.IGNORECASE) for p in patterns]


PATTERNS = {
    # Strong structural words: a line that says "arity" or "prefix" is about
    # reconstructing prefix application even if it also quotes an `if`.
    "nested-call-arity": _c(
        r"\barity\b",
        r"\bprefix\b",
        r"\bnest",
        r"\bparenthes",
        r"\bparens?\b",
        r"\bpars(?:e|es|ed|ing)\b",
        r"\bapplication\b",
        r"\barguments?\b",
        r"\bcalls?\b",
        r"\bapply\b",
        r"\bassociat",
        r"\bgroup",
        r"\bunambiguous",
    ),
    "let": _c(
        r"\blet\b(?!['\u2019])",  # the keyword, not the English "Let's"
        r"\blet-?binding",
    ),
    "if": _c(
        r"`if\b",
        r"\bif\s+lines?\b",
        r"\bif\s+conditions?\b",
        r"\bif\s+expressions?\b",
        r"\bif\s+branch",
        r"\bguard\b",
        r"\bif\b[^.]{0,25}\b(?:then|else|returns?|cond)",
    ),
    "lam": _c(
        r"\blams?\b",
        r"\blambda",
    ),
    "list": _c(
        r"\blist literal",
        r"\[\s*\]",                       # the empty literal
        r"\[\s*[^\]\[]*\s+\S[^\]\[]*\]",  # bracketed items, not `[0-9]`
        r"\bbrackets?\b",
        r"\bsquare bracket",
        r"\bempty (?:list|T)\b",
    ),
    "operators": _c(
        r"`(?:[+\-<>*/%]=?|==)`",
        r"(?<=[\s(])[+\-<>*/%]=?(?=[\s)`])",
        r"\boperators?\b",
        r"\binfix\b",
        r"\bprecedence\b",
        r"\barithmetic\b",
    ),
    "type": _c(
        r"\btype annot",
        r"\bannotat",
        r"->",
        r":(?:i64|f64|str|bool|list)\b",
        r"\bheader\b",
    ),
    "blocks": _c(
        r"\bindent",
        r"\bdedent",
        r"\b(?:body|nested|inner|each)\s+blocks?\b",
        r"\bwhitespace\b",
        r"\bnewlines?\b",
        r"\btabs?\b",
        r"\bcolumn\b",
    ),
}


def constructs(line):
    """Every construct a line talks about, in CONSTRUCTS order."""
    return [k for k in CONSTRUCTS if any(p.search(line) for p in PATTERNS[k])]


def syntax_lines(text):
    """Non-blank lines that `reasoncls` tags `syntax`."""
    return [
        line for line in text.split("\n")
        if line.strip() and "syntax" in reasoncls.labels(line)
    ]


def classify_text(text):
    """Classify the syntax passages of one reasoning text.

    Returns `lines` (number of syntax passages), `total` (their non-blank
    characters), `matched` (chars per construct, overlaps allowed) and
    `primary` (chars per construct assigned once, plus `other`).
    """
    matched = {k: 0 for k in CONSTRUCTS}
    primary = {k: 0 for k in CONSTRUCTS + ["other"]}
    lines = syntax_lines(text)
    total = sum(len(line) for line in lines)
    for line in lines:
        hits = constructs(line)
        for k in hits:
            matched[k] += len(line)
        primary[hits[0] if hits else "other"] += len(line)
    return {
        "lines": len(lines),
        "total": total,
        "matched": matched,
        "primary": primary,
    }


def classify_session(session):
    result = classify_text(reasoncls.reasoning_text(session))
    result["name"] = session.get("name")
    result["lang"] = session.get("lang")
    return result


def load(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def aggregate(sessions, lang):
    """Aggregate classified syntax passages of one language."""
    sessions = [s for s in sessions if s.get("lang") == lang]
    total = 0
    lines = 0
    tagged = {k: 0 for k in CONSTRUCTS}
    matched = {k: 0 for k in CONSTRUCTS}
    primary = {k: 0 for k in CONSTRUCTS + ["other"]}
    per_session = {k: [] for k in CONSTRUCTS + ["other"]}
    for session in sessions:
        c = classify_text(reasoncls.reasoning_text(session))
        total += c["total"]
        lines += c["lines"]
        for k in CONSTRUCTS:
            if c["matched"][k]:
                tagged[k] += 1
            matched[k] += c["matched"][k]
            primary[k] += c["primary"][k]
        primary["other"] += c["primary"]["other"]
        if c["total"]:
            for k in CONSTRUCTS + ["other"]:
                per_session[k].append(100 * c["primary"][k] / c["total"])
    rows = []
    for k in CONSTRUCTS + ["other"]:
        rows.append({
            "construct": k,
            "sessions": tagged.get(k, 0),
            "matched_share": 100 * matched.get(k, 0) / total if total else 0.0,
            "primary_share": 100 * primary[k] / total if total else 0.0,
            "median_share": statistics.median(per_session[k]) if per_session[k] else 0.0,
        })
    return {
        "lang": lang,
        "sessions": len(sessions),
        "lines": lines,
        "chars": total,
        "rows": rows,
    }


def table(agg):
    lines = [
        f"{agg['lang']}: {agg['sessions']} sessions, {agg['lines']} syntax "
        f"passages, {agg['chars']} syntax chars",
        f"{'construct':18} {'tagged':>7} {'matched%':>9} {'primary%':>9} {'median%':>8}",
    ]
    for row in agg["rows"]:
        lines.append(
            f"{row['construct']:18} {row['sessions']:7} "
            f"{row['matched_share']:8.1f}% {row['primary_share']:8.1f}% "
            f"{row['median_share']:7.1f}%"
        )
    return "\n".join(lines)


def quotes(sessions, lang, limit, width=200):
    """Up to `limit` short example lines per construct, deduplicated."""
    sessions = [s for s in sessions if s.get("lang") == lang]
    picked = {k: [] for k in CONSTRUCTS}
    seen = set()
    for session in sessions:
        for line in syntax_lines(reasoncls.reasoning_text(session)):
            hits = constructs(line)
            if not hits:
                continue
            key = line.strip()
            if key in seen:
                continue
            seen.add(key)
            k = hits[0]
            if len(picked[k]) < limit:
                text = " ".join(key.split())
                if len(text) > width:
                    text = text[: width - 1] + "\u2026"
                picked[k].append((session.get("name"), text))
    return picked


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("logs", nargs="+", metavar="LOG")
    ap.add_argument("--lang", default="aleph", choices=["aleph", "python", "all"])
    ap.add_argument("--quotes", type=int, default=0, metavar="N",
                    help="print up to N example lines per construct")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    sessions = []
    for path in args.logs:
        sessions.extend(load(path))

    langs = ["aleph", "python"] if args.lang == "all" else [args.lang]
    aggs = [aggregate(sessions, lang) for lang in langs]
    if args.json:
        print(json.dumps(aggs, indent=2))
        return 0
    print("\n\n".join(table(a) for a in aggs))
    if args.quotes:
        for lang in langs:
            picked = quotes(sessions, lang, args.quotes)
            print(f"\n{lang} quotes:")
            for k in CONSTRUCTS:
                print(f"\n{k}:")
                for name, text in picked[k]:
                    print(f"  [{name}] {text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
