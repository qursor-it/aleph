# Anatomy of Aleph syntax reasoning (T-100)

Which syntax construct the model is actually thinking about while it writes
Aleph, broken out of the `syntax` passages that `reasoncls.py` finds. This is
notes for the owner's option-D decision (a language change); it is not a new
experiment, changes no ADR, spec or compiler, and every number comes from the
two reasoning logs already in `experiments/results/`.

## What was run

```sh
cd experiments/devprobe
python3 -m unittest test_syntaxcost          # 19 offline tests, fixtures only
python3 syntaxcost.py ../results/EXP-002-reasoning.jsonl --lang aleph
python3 syntaxcost.py ../results/EXP-002-varB.jsonl --lang aleph
python3 syntaxcost.py ../results/EXP-002-reasoning.jsonl \
    ../results/EXP-002-varB.jsonl --lang aleph           # combined
```

Inputs (Aleph sessions only):

| log | task | sessions | syntax passages | syntax chars |
|---|---|---:|---:|---:|
| `EXP-002-reasoning.jsonl` | T-089, plain `llms.txt` | 30 | 961 | 290,746 |
| `EXP-002-varB.jsonl` | T-095, syntax-first `llms-syntax.txt` | 90 (30×3) | 3,175 | 840,938 |
| combined | both | 120 | 4,136 | 1,131,684 |

## Method

A *syntax passage* is any non-blank reasoning line that `reasoncls.labels`
tags `syntax` — the same keyword heuristic as `reasoning.md`; a line may also
carry other tags. `syntaxcost.py` then labels that line with every construct
it mentions and assigns it one *primary* construct in `CONSTRUCTS` order
(structural parse words first, because a line that says "arity" or "parse" is
about reconstructing prefix application even when it quotes an `if`):

`nested-call-arity > let > if > lam > list > operators > type > blocks`

`matched%` is the share of syntax characters in passages that mention the
construct (overlaps allowed) and answers "how often is this construct in
play"; `primary%` assigns each passage once and answers "what is this passage
about". `median%` is the median of the per-session primary share. The labels
are keyword heuristics, not a parser, so the quotes below are there to check
them by hand. Lines are split exactly as in `reasoncls.py` (non-blank lines,
up to the first syntax marker).

## Result (combined, 120 Aleph sessions)

Ranked by `primary%` (what a passage is about), with `matched%` for
prevalence:

| construct | sessions tagged | matched% | primary% | median% |
|---|---:|---:|---:|---:|
| nested-call arity counting | 120/120 | 61.6 | **61.6** | 59.3 |
| type annotations / headers | 120/120 | 37.6 | **11.2** | 10.8 |
| `let` | 92/120 | 19.8 | **6.9** | 4.6 |
| `if` | 88/120 | 32.9 | 4.1 | 0.0 |
| blocks / indentation | 80/120 | 9.7 | 2.5 | 0.0 |
| `lam` | 64/120 | 14.9 | 2.3 | 0.0 |
| list literals | 73/120 | 11.3 | 2.2 | 0.0 |
| operators (`+ - < ==` …) | 108/120 | 37.6 | 2.0 | 0.0 |
| other | – | – | 7.2 | 6.2 |

The baseline and variant B logs agree on the anatomy (primary%):
nested-call arity 59.6 vs 62.3, type 12.1 vs 10.9, `let` 8.2 vs 6.4,
`if` 5.1 vs 3.8, blocks 3.7 vs 2.1, operators 1.3 vs 2.3. The syntax-first
spec (variant B) did not change *what* the model reasons about, only how much.

Reading the table:

- **Nested-call arity counting is the whole story.** 61.6% of syntax
  characters are primarily about how a prefix expression splits into
  arguments: arity, nesting, "no parens", which call consumes which.
- **Operators are everywhere but rarely the topic.** They appear in 37.6% of
  syntax characters (inside quoted code) but are the primary subject of only
  2.0%. An infix-arithmetic change would touch a small slice of this cost;
  the operator symbols are usually just the payload of an arity question.
- **Type annotations are mostly "keep the header".** 11.2% primary, and the
  quotes are about preserving/reproducing the given `n:i64` / `->` header,
  not about choosing types.
- `let` and `if` are secondary (6.9% and 4.1% primary). `if` is frequently
  mentioned incidentally (code examples), which is why its matched share is
  high.

## Quotes (2 per top construct)

Verbatim reasoning lines, shortened with `…`.

**Nested-call arity**

1. `HumanEval_39_prime_fib`: "Potential issue: `nodiv n + d 1` maybe `+`
   parse with `d` `1`; good. But `nodiv` arity 2, first `n`, second
   `+ d 1`. Good."
2. `HumanEval_21_rescale_to_unit`: "Need question: Is `if == hi lo map ...`
   parse `==` with args `hi` `lo`, then map. Fine."

**Type annotations / headers**

1. `HumanEval_119_match_parens`: "Need `fn stat s:str -> bal` then ex then
   body line."
2. `HumanEval_0_has_close_elements`: "Let's think about language grammar
   more: Is function parameter type list f64 syntax okay? yes
   `numbers:list f64`."

**`let`**

1. `HumanEval_118_get_closest_vowel`: "But `let` inside expression? No, lets
   only body statements, not expression?"
2. `HumanEval_91_is_bored`: "Could there be issue that `isbored` body uses
   `let st` then `let a` then `let p` then final `if`. Good."

## Candidate changes (one per top construct, for the owner to decide)

Nothing here is recommended on these notes alone; each would need an
experiment (the T-088/T-092 runner, same 30-problem sample) before adoption.

1. **Nested-call arity → optional parentheses (option D).** Allow `( … )` to
   group an argument, still prefix and arity-directed. It directly targets
   the construct that owns 61.6% of syntax reasoning: the model could write
   the tree it already thinks in instead of re-deriving it from arity.
   Expected effect: the largest available cut in syntax reasoning; cost is
   extra tokens whenever parentheses are used (they do not have to be used),
   so the net on tokens/solved must be measured, not assumed.
2. **Type annotations → optional, inferred parameter/return types.** A terse
   `fn name a b` header whose types come from the `ex` lines and body.
   Expected effect: removes the ~11% of syntax characters spent
   re-reading/reproducing the header; risk is that type errors move from the
   header to the checker. Note most of this slice is *copying a header the
   benchmark already gives*, so the gain may be small on HumanEval and this is
   the weakest of the three.
3. **`let` → expression-level `let`.** Allow `let` wherever an expression is
   allowed (not only as a body line), so bindings no longer need to be
   hoisted above `if`/`do` lines. Expected effect: removes the ~7% of syntax
   characters spent on body order and on whether `let` may appear inside an
   expression; smaller and more local than option D.

## Limits / anomalies

- The labels are keyword heuristics; a line that mentions `if` or an operator
  inside a quoted snippet is counted as *mentioning* it (`matched%`) even when
  the passage is an arity question (`primary%` handles the ranking).
- `reasoncls` itself tags a line `syntax` on broad words (`parse`,
  `expression`, `arguments`); the API-parsing lines (`int` parses a string)
  land in `nested-call-arity` too. The 61.6% is therefore an upper bound on
  prefix-grammar talk, but the direction is stable across both logs (120
  sessions) and both spec variants.
- `other` (7.2%) is syntax-tagged lines with no construct keyword, usually
  free-form code drafting.
- Numbers are characters, not tokens: the harness records reasoning tokens
  only for some models (T-099 qwen reported 0), so chars are the common unit.
