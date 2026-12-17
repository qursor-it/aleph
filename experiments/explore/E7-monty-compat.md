---
id: E7
title: Do the paid Python programs run unchanged in Monty?
status: building
branch: agent/loop-parens
---

**Question.** Monty (pydantic-monty, a restricted Python interpreter written in Rust, with no filesystem or network unless the host grants it) is an existing way to run agent-written code under host control. If the Python programs the models already wrote pass unchanged inside Monty, the "safe subset" Aleph aims at already exists for Python, with no new language to learn. This is a compatibility count, not a pivot: no model calls.

**Data.** The final and first-round Python programs already paid for: EXP-005 C1 (`EXP-005-{haiku55,sonnet55}-python-r{1,2,3}.jsonl`, DeepSeek C1 Python logs) and the hard suite Python arm (`EXP-005-hard-deepseek-python.jsonl`). Only pure-code problems count: HumanEval (no I/O beyond the function). The hard suite reads stdin and files; those programs are counted separately and reported as "needs host I/O" when Monty refuses them.

**Measure.** For each program: does it parse and run in Monty, and does it pass the same hidden tests as under CPython. Report per source log: n, passed under CPython, passed under Monty, the list of Monty refusals grouped by cause (unsupported syntax, missing stdlib module, missing builtin, I/O).

**Criterion (set before running).** Compatible if at least 95% of the CPython-passing pure-code programs also pass in Monty, both for first-round and for final programs. Below 95%, list what is missing. Either outcome is written under Outcome; no follow-up spend is implied.

**Tools.** Monty 1.6.0 is installed by the orchestrator in `~/opt/monty-venv` (`~/opt/monty-venv/bin/python -c 'import pydantic_monty'`). The tool lives in `experiments/tools/monty/` (Python, standard library plus that venv only for the run step), with offline tests on fixture programs.

**Outcome (T-142, 17 Dec 2026 — criterion MET).** Offline compatibility count, no model calls. Tool `experiments/tools/monty/monty_compat.py` (12 offline tests, 2 Monty fixture tests skipped outside the venv, 0 failing), run with `~/opt/monty-venv/bin/python` against pydantic-monty 1.6.0; full JSON/markdown report in `.agent-tmp/t142-monty.{json,md}` (gitignored, reproducible by the README command). CPython results recomputed with the same hidden tests match every log record (0 mismatches); hard-suite programs have their own log.

HumanEval (pure code), first-round and final programs per source log (n, CPython pass, Monty pass):

| source log | n | first CPython | first Monty | final CPython | final Monty |
|---|---:|---:|---:|---:|---:|
| `EXP-005-haiku55-python-r1.jsonl` | 156 | 153 | 151 | 152 | 150 |
| `EXP-005-haiku55-python-r2.jsonl` | 156 | 152 | 150 | 152 | 150 |
| `EXP-005-haiku55-python-r3.jsonl` | 156 | 154 | 152 | 153 | 151 |
| `EXP-005-sonnet55-python-r1.jsonl` | 156 | 154 | 153 | 153 | 152 |
| `EXP-005-sonnet55-python-r2.jsonl` | 156 | 154 | 153 | 153 | 152 |
| `EXP-005-sonnet55-python-r3.jsonl` | 156 | 154 | 153 | 153 | 152 |
| `EXP-002-humaneval.jsonl` (DeepSeek python) | 468 | 465 | 459 | 460 | 454 |
| **pooled** | **1404** | **1386** | **1371 (98.92%)** | **1376** | **1361 (98.91%)** |

Criterion: compatibility is 1371/1386 (98.9%) for first-round and 1361/1376 (98.9%) for final programs, both above 95% (also every source log and every model pooled: Haiku 453/459 first, 451/457 final; Sonnet 459/462 first, 456/459 final; DeepSeek 459/465 first, 454/460 final). **Compatible: criterion MET.** 15 CPython-passing programs are refused per kind (8 distinct HumanEval problems), no tests failed once Monty ran the hidden tests:

| cause | detail | first | final |
|---|---|---:|---:|
| other runtime error | `TypeError: callable replacement is not yet supported in re.sub()` | 4 | 4 |
| other runtime error | `AttributeError: 'float' object has no attribute 'is_integer'` | 3 | 3 |
| other runtime error | `AttributeError: 'dict' object has no attribute '__getitem__'` | 2 | 2 |
| unsupported syntax | parser does not yet support the `del` statement | 2 | 2 |
| unsupported syntax | parser does not yet support `yield` expressions | 1 | 1 |
| missing builtin | `NameError: name 'bytearray' is not defined` | 1 | 1 |
| missing stdlib module | `ModuleNotFoundError: No module named 'operator'` | 1 | 1 |
| missing stdlib module | `ModuleNotFoundError: No module named 'string'` | 1 | 1 |

What is missing, if Monty wanted the rest: callable replacements in `re.sub` (4), `float.is_integer` (3), a dict protocol method in `HumanEval_19_sort_numbers` (`__getitem__`, 2), `del` (2), generators/`yield` (1), `bytearray` (1), stdlib `operator` (1) and `string` (1).

Hard suite, counted separately and not in the 95% criterion: `EXP-005-hard-deepseek-python.jsonl`, 144/150 first-round and 150/150 final programs pass CPython. All 144 first and 150 final programs need host I/O (files or `sys.argv`); Monty without host I/O passes 0 and reports 144/144 first and 150/150 final as needs host I/O. First-look refusal causes (final): other runtime error 67 (`IndexError` on `sys.argv` 31, `sys.exit` missing 16, `str`/`bytes` `maketrans` 6, `Errors` argument 5, `stdout.buffer` 3, `TypeError` regex 3, other 3), `I/O` `PermissionError` 54, unsupported syntax 15 (class inheritance/metaclasses 9, `del` 6), missing stdlib module 13 (`heapq` 10, `array` 2, other 1), one program completes without reading inputs (`sys.argv` early return). None can be checked against hidden tests without host I/O.
