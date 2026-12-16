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

**Outcome.**
