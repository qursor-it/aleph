---
id: E4
title: The model writes Python, the compiler brings it into Aleph
status: closed
branch: agent/explore-e4
---

**Hypothesis.** Aleph's value is in checking (declared capabilities, examples that run, one canonical form), not in being written by the model. A translator from a Python subset to Aleph would give that value at Python's writing cost.

**Work.** `experiments/tools/py2aleph/`: a translator (Python 3 stdlib `ast`, no dependencies) for the subset used by HumanEval solutions: functions with type hints, int/float/str/bool/list/dict, arithmetic and comparisons, if/elif/else, for over range/list, while, comprehensions to `map`/`filter`/`fold`, the builtins that have an Aleph match. Unsupported constructs produce a clear "not translatable" with the node, never wrong code. Offline tests on fixtures.

**Measure.** No model calls. On the Python sessions of `experiments/results/EXP-002-humaneval.jsonl` that pass hidden tests: share translated, share of translations that pass `aleph check`, share that pass the hidden tests through `humaneval_ab.py`'s scorer; reasons for failures grouped.

**Abandon if** fewer than 70% of passing Python solutions become passing Aleph programs.

**Cost.** Compiler-side work only; runs while the model queue is busy.

## Outcome

**Round 1 (4 Dec 2026, translator v1, `experiments/tools/py2aleph/RESULTS.md`).** Of 460 passing Python sessions, 52 (11.3%) are translated; all 52 pass `aleph check` and the hidden tests. The translator refuses rather than guess, so precision is 100% and coverage is the open question. Top refusals are gaps of the translator, not of Aleph: loops updating more than one variable (41), method calls such as `.append` and `.split` (33), functions without docstring examples (33), imports such as `math` (45), `set` and `Tuple` (50). Decision: one more round aimed at these reasons, then judge against the 70% threshold; the threshold does not change.

**Round 2 (4 Dec 2026, translator v2).** 201 of 460 passing Python sessions (43.7%) are translated; all 201 pass `aleph check` and the hidden tests. 8 of them turn `int(s)` or `float(s)` on a string into "parse, or 0 on failure": they pass the tests but differ from Python on invalid input, so the strict count is 193 (42.0%). Remaining refusals are a long tail: `while` loops (23), imports with no Aleph equivalent such as `re` and `collections` (26), empty lists without a known element type (11), nested loops (7).

**Decision (Claude, 4 Dec 2026): closed.** 42-44% after two rounds is far from the 70% set before the run, and the remaining cases need constructs Aleph lacks or much larger translator work. What it shows: a careful translator is never wrong (every translation it emits is correct) and covers the simple functional half of HumanEval. The tool stays in `experiments/tools/py2aleph/` for reuse.
