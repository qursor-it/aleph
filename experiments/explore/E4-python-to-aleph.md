---
id: E4
title: The model writes Python, the compiler brings it into Aleph
status: building
branch: agent/explore-e4
---

**Hypothesis.** Aleph's value is in checking (declared capabilities, examples that run, one canonical form), not in being written by the model. A translator from a Python subset to Aleph would give that value at Python's writing cost.

**Work.** `experiments/tools/py2aleph/`: a translator (Python 3 stdlib `ast`, no dependencies) for the subset used by HumanEval solutions: functions with type hints, int/float/str/bool/list/dict, arithmetic and comparisons, if/elif/else, for over range/list, while, comprehensions to `map`/`filter`/`fold`, the builtins that have an Aleph match. Unsupported constructs produce a clear "not translatable" with the node, never wrong code. Offline tests on fixtures.

**Measure.** No model calls. On the Python sessions of `experiments/results/EXP-002-humaneval.jsonl` that pass hidden tests: share translated, share of translations that pass `aleph check`, share that pass the hidden tests through `humaneval_ab.py`'s scorer; reasons for failures grouped.

**Abandon if** fewer than 70% of passing Python solutions become passing Aleph programs.

**Cost.** Compiler-side work only; runs while the model queue is busy.

## Outcome
