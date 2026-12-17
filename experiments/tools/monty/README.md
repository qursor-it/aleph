# E7 Monty compatibility count

Offline tool for the E7 card (`experiments/explore/E7-monty-compat.md`): does
each paid Python program also parse, run and pass its hidden tests unchanged in
Monty 1.6.0? No model calls.

## Data

Defaults, relative to the repository root:

- HumanEval (pure code): the first-round and final Python programs of
  `EXP-005-haiku55-python-r1..3.jsonl`, `EXP-005-sonnet55-python-r1..3.jsonl`
  and the `lang == "python"` records of `EXP-002-humaneval.jsonl` (DeepSeek).
- Hard suite, counted separately: the first and final round programs of
  `EXP-005-hard-deepseek-python.jsonl` (one session per task x seed).

For every program the tool recomputes the CPython result with the same hidden
tests the runners used (`humaneval-python.jsonl` for HumanEval, `suite.py` for
the hard suite), and records any disagreement with the log. CPython-passing
programs are then run in a fresh Monty session. HumanEval programs run with
their hidden tests inside Monty; hard-suite programs are run alone because the
tasks read input files or `sys.argv`, which Monty refuses without host I/O.
Those programs are reported as `needs host I/O`, with their first refusal cause,
and are not part of the 95% criterion.

Refusal causes: `unsupported syntax` (Monty syntax error or parser
`NotImplementedError`), `missing stdlib module` (`ModuleNotFoundError`),
`missing builtin` (`NameError` on a CPython builtin), `I/O` (filesystem
permission/OS error), plus `other runtime error` and `timeout` for anything
else. A program that runs and fails its hidden assertions is `tests failed`, not
a refusal.

## Commands

The logic and tests are standard-library-only; the run step imports
`pydantic_monty` from the Monty venv:

```sh
# Full report (markdown to stdout, or files with --out/--markdown)
~/opt/monty-venv/bin/python experiments/tools/monty/monty_compat.py run \
    --out REPORT.json --markdown REPORT.md

# Custom logs or fewer workers (default 2; one compiler/test at a time on the VPS)
~/opt/monty-venv/bin/python experiments/tools/monty/monty_compat.py run \
    --log experiments/results/EXP-005-haiku55-python-r1.jsonl --workers 1

# Tests: stdlib-only (Monty fixture tests skip), or the full set in the venv
cd experiments/tools/monty
python3 -m unittest -v test_monty_compat
~/opt/monty-venv/bin/python -m unittest -v test_monty_compat
```

`fixtures/` holds tiny Python programs used by the tests to cover a passing
solution, a wrong answer, syntax errors, a missing stdlib module, a missing
builtin, an unsupported runtime feature, and I/O.
