# Aleph reasoning classification (T-090)

What a model *thinks about* when it writes Aleph, measured on the 30-problem
EXP-002 reasoning log from T-089. This is a diagnosis of the token cost, not
a new experiment: no new model calls, every number comes from
`experiments/results/EXP-002-reasoning.jsonl`.

## What was run

```sh
cd experiments/devprobe
python3 -m unittest test_reasoncls            # 14 offline tests, fixtures only
python3 reasoncls.py ../results/EXP-002-reasoning.jsonl --lang all
```

Log: 60 sessions (30 Aleph, 30 Python), DeepSeek v4.1 flash,
`opencode:opencode-go/deepseek-v4.1-flash`, rep 1, `--thinking` (T-089).
Reasoning characters are non-blank characters; the earlier T-089 report
counted 628k / 32k including blank lines, here it is 620,461 / 31,930.

`reasoncls.py` splits the reasoning into non-blank lines. A line gets every
category whose marker matches, and is then assigned to exactly one *primary*
category in this order (most specific first):

`python-draft > spec-lookup > syntax > examples > problem`, else `other`.

`primary%` sums each line once (shares sum to 100%), `matched%` counts every
line where the category appears (overlaps allowed), `median%` is the median
of the per-session primary share. The markers are keyword heuristics, not a
parser; the ten sessions below check them by hand.

## Result

Aleph: 30 sessions, 620,461 reasoning chars.

| category | sessions tagged | primary% | median% | matched% |
|---|---:|---:|---:|---:|
| python-draft | 5/30 | 0.2 | 0.0 | 0.2 |
| spec-lookup | 28/30 | 16.0 | 14.2 | 16.0 |
| syntax | 30/30 | 37.6 | 40.4 | 46.9 |
| examples | 30/30 | 15.5 | 12.6 | 42.6 |
| problem | 30/30 | 6.2 | 4.7 | 30.2 |
| other | – | 24.5 | 22.6 | – |

Python control: 30 sessions, 31,930 reasoning chars.

| category | sessions tagged | primary% | median% | matched% |
|---|---:|---:|---:|---:|
| python-draft | 11/30 | 9.6 | 0.0 | 9.6 |
| spec-lookup | 2/30 | 4.7 | 0.0 | 4.7 |
| syntax | 11/30 | 14.5 | 0.0 | 20.7 |
| examples | 15/30 | 20.6 | 0.0 | 29.1 |
| problem | 30/30 | 20.9 | 11.9 | 56.0 |
| other | – | 29.7 | 13.3 | – |

**Main cause: learning and writing Aleph, not solving the problem.**
Syntax (prefix notation, arity, parsing, parentheses, indentation) plus
spec-lookup (which builtin exists, its name/signature, `primitive`, the
`builtins:` list) is 53.6% of Aleph reasoning characters against 19.2% for
Python. Reasoning about the task itself is 6.2% against 20.9%. Examples are
comparable (15.5% vs 20.6%). Python drafts are almost absent (0.2% vs 9.6%):
the model rarely falls back to Python, it spends its budget inventing valid
Aleph. `other` (24.5%) is mostly the Aleph code it drafts and free-form
planning that carries no marker.

The huge Aleph/Python total (19.4x characters) is therefore not a problem
difficulty gap — the same 30 problems are solved — it is the price of
constructing the language from the spec.

## Ten sessions read by hand

Quotes are verbatim, shortened with `…`.

1. `HumanEval_45_triangle_area` (975 chars, primary syntax 100%). The
   shortest session is pure prefix-parsing: *"Need parse arity. `+ …` style.
   … Need parentheses not allowed, but application is prefix and arity
   determines."* Nothing about the area formula beyond one line.
2. `HumanEval_29_filter_by_prefix` (1,838; syntax 59.9, spec-lookup 22.3).
   *"Check lam binder s, calls starts s prefix. `filter (A->bool),list
   A->list A`. Good. But T005: params/lets/binders may not reuse …"* — it
   checks both the builtin type and a naming rule before writing one line.
3. `HumanEval_2_truncate_number` (9,260; syntax 38.5, spec-lookup 15.9). It
   first dumps every builtin (*"We have builtins: abs, at, cat, chr, …"*),
   then: *"Builtins no floor/trunc/to int conversion for f64. tof only i64 ->
   f64."* The fractional-part trick follows from a spec search.
4. `HumanEval_0_has_close_elements` (14,137; syntax 38.9, examples 19.1).
   *"Need understand Aleph syntax carefully. … No parentheses; arity."* and
   later *"Aleph builtins: sort list T->list T primitive, f64 primitive."*
5. `HumanEval_39_prime_fib` (52,243; syntax 29.2, examples 21.7, problem
   12.2). *"Need know constraints: no loops except recursion. … Need write
   valid syntax."* Even the primality plan starts from the language limits.
6. `HumanEval_75_is_multiply_prime` (30,852; examples 29.0, syntax 25.8).
   It reasons about the task and recalls the original suite: *"def
   is_multiply_prime(a):"*, *"assert candidate(30) == True"* (the 2.8%
   `python-draft` class), then implements in Aleph.
7. `HumanEval_78_hex_key` (32,197; syntax 40.1, spec-lookup 7.6). *"Need
   infer available builtins. … `or` is prefix? … arity and precedence? No
   precedence specified?"* It resolves the grammar before filtering digits.
8. `HumanEval_91_is_bored` (47,277; syntax 43.3, spec-lookup 12.3). *"Need
   think carefully syntax and constraints. … Could use split? … No replace
   builtin."* It also drafts a Python/JS one-liner (*"return
   s.split(/[.?!]/)…"*), a rare fallback.
9. `HumanEval_118_get_closest_vowel` (57,575; 2 rounds; syntax 32.0,
   examples 24.2, spec-lookup 18.1). Round 1 is syntax plus examples; the
   feedback round is mostly line-by-line canonicalization: *"F001 canonical
   order: items order? … Canonical line1 getclosestvowel, line2 doc…"*. It
   also finds its own wrong `ex` by hand: *"E002 line18 … expected \"o\",
   found \"\"."*
10. `HumanEval_119_match_parens` (16,589; 2 rounds; syntax 43.7,
    spec-lookup 11.0). It reasons through the algorithm quickly, then
    spends the rest on record syntax: *"The record constructor name is the
    type name itself, not a separate ctor? Spec: `type NAME FIELD*` … So
    constructor is the type name `bal`."* and rewrites `state` to `bal`.

In all ten, the problem-specific reasoning is a minority; the model is
mostly resolving a grammar and a builtin/spec question, and often checks an
example it is itself constructing.

## Caveats

- Keyword heuristics, one model, one run, 30 problems. A line can mention
  both syntax and an example; the primary table resolves that by a fixed
  priority, the matched table shows the overlap.
- False positives exist and are visible in the tiny classes: the prose line
  *"return none str."* is tagged `python-draft` because it starts with
  `return`. At 0.2% it cannot change the conclusion.
- `examples` (42.6% matched) and `problem` (30.2% matched) overlap heavily
  with syntax lines, because a sentence like *"check `ex scan …` parses"*
  mentions both. That is why the exclusive primary column is the one used
  for the shares.
- `other` is not a failure class: it is drafting and prose without a marker,
  and it is larger for Aleph because Aleph drafts are longer.

## Next

The cost is upstream of the code: prefix syntax/arity and builtin discovery.
The planned variants test that directly — T-091/T-092 add solved Aleph
examples (few-shot) to see whether examples, not prose, cut the syntax and
spec-search text; T-093 fixes the per-run prompt-overhead calibration so the
token comparison across runs is exact.
