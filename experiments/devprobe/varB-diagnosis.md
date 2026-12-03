# Variant B first-round failures (T-096)

Diagnosis of the 17 first-round failures in
`experiments/results/EXP-002-varB.jsonl` (30 sampled problems x 3 reps,
syntax-first spec) against the baseline failures on the same 30 problems in
`experiments/results/EXP-002-humaneval.jsonl` (Aleph rows only).

All numbers come from those two logs and the current compiler:

```sh
PATH="$HOME/.cargo/bin:$PATH" cargo build
python3 experiments/devprobe/diagnose_varB.py --resamples 10000   # table below
python3 experiments/devprobe/test_diagnose_varB.py                # 10 offline tests
```

The replay runs `aleph check --json` on each round-1 `code` and again after
`aleph fmt`. It never runs tests; pass/fail is the recorded `first` field, so
no hidden test is read. The replay's first error code matches the recorded
first code for 17/17 varB and 9/9 baseline failures, so the current compiler
(HEAD `d1eabf0`) reproduces the run.

## Pass@1 and the sample-noise interval

| arm | sessions | first-round pass | pass@1 |
|---|---|---|---|
| varB (syntax-first spec) | 90 | 73 | 0.811 |
| baseline (same 30 problems) | 90 | 81 | 0.900 |

Paired bootstrap over problems (10,000 resamples, keeping the 3 reps of a
problem together, seed 0):

- gap varB - baseline = **-0.089** (8 sessions)
- 95% CI **[-0.189, +0.011]**
- one-sided p(gap >= 0) = **0.045**

The two-sided interval includes 0: a drop of this size on 30 problems cannot
be told apart from sample noise at the usual 5% level.

## Failures by first error code after `aleph fmt`

| first code | varB | baseline |
|---|---|---|
| P002 (arity, plus P001/P003) | 7 | 2 |
| L002 (invalid token) | 4 | 2 |
| T001 (type mismatch, plus T003) | 3 | 0 |
| E002 (example fails) | 2 | 3 |
| clean but hidden-test wrong | 1 | 2 |

`aleph fmt` changes no code and removes no error in either arm (fmt succeeds on
the parseable answers and leaves the same codes).

## Root cause of each failure (read by hand)

| cause | varB | baseline |
|---|---|---|
| multi-line `doc "..."` string (newline inside the string) | 4 | 0 |
| escaped `\n` in a string, or a ``` fence in the answer | 0 | 2 |
| Python-style `if` (2-arg guard as the last body line, or a block) | 7 | 2 |
| type mismatch on an `ex`/builtin result | 3 | 0 |
| example line fails | 2 | 3 |
| clean but wrong answer (hidden test) | 1 | 2 |

varB sessions:

- L002, multi-line doc: `HumanEval_21_rescale_to_unit` r1/r2,
  `HumanEval_119_match_parens` r1, `HumanEval_101_words_string` r2.
- P002: `HumanEval_118_get_closest_vowel` r1, `HumanEval_127_intersection` r1,
  `HumanEval_129_minPath` r1, `HumanEval_72_will_it_fly` r2,
  `HumanEval_91_is_bored` r3, `HumanEval_155_even_odd_count` r3,
  `HumanEval_161_solve` r3.
- T001: `HumanEval_151_double_the_difference` r1,
  `HumanEval_119_match_parens` r2, `HumanEval_78_hex_key` r3.
- E002: `HumanEval_56_correct_bracketing` r1,
  `HumanEval_155_even_odd_count` r1.
- clean/wrong: `HumanEval_39_prime_fib` r3.

Baseline sessions:

- L002: `HumanEval_63_fibfib` r3 (literal `\n` inside the doc string),
  `HumanEval_129_minPath` r3 (answer wrapped in a ```aleph fence).
- P002: `HumanEval_119_match_parens` r1, `HumanEval_2_truncate_number` r3.
- E002: `HumanEval_88_sort_array` r2, `HumanEval_119_match_parens` r2,
  `HumanEval_123_get_odd_collatz` r3.
- clean/wrong: `HumanEval_39_prime_fib` r1, `HumanEval_129_minPath` r1.

## What the failures are not

The syntax-first reorganisation targeted the prefix grammar and the builtin
table. The extra varB failures are not in those categories:

- The 4 multi-line doc strings are a formatting habit (Python docstrings); the
  reorganisation did not touch `doc`, and `aleph fmt` cannot repair a string
  with a raw newline.
- Most of the 7 P002 answers use Python-style `if`: a guard line `if C` with
  no value after the condition, or a block `if` as the last body line. They
  are about the shape of `if` (T-065 guard rule), not about reading a prefix
  call.
- The 3 T001 answers use a field or builtin result with the wrong type
  (`.b` on a non-record, `index` result used as a bool); the builtin table
  states those signatures already.

The baseline's 2 L002 are a different mistake (escaped newline, markdown
fence), so the L002 column is not comparable across arms.

## Decision needed

No language change follows from this. The evidence does not show that the
syntax-first text caused the 8-session drop: the interval is wide and the
extra failures are model habits (docstrings, Python `if`) that the new text
did not address. It also does not show variant B helps. Both prompt variants
(A, B) failed to cut reasoning, so the next cost lever belongs to the
orchestrator. If more confidence is wanted, rerun varB and baseline on all
156 problems (the full baseline already exists); 30 problems cannot separate
an 8-session gap.

## Caveats

- Causes are a manual reading of the first diagnostic plus the multiline-doc
  test; the script only automates the code counts and the bootstrap.
- `pass@1` uses the harness' recorded outcome; the replay is compile-only, so
  "clean" is not "correct".
- The bootstrap resamples problems, not sessions; the 30-problem sample was
  fixed before the runs (`random.Random(2026).sample(sorted(names), 30)`).
