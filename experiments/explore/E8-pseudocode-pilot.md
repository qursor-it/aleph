---
id: E8
title: Given the algorithm, can the model write it in Aleph? (pseudocode pilot)
status: building
branch: agent/loop-parens
---

**Question.** On the hard suite (T-121, DeepSeek) Aleph solves 67/150 against Python 150/150, and 460/573 failed rounds fail the static check. If the bottleneck is only syntax, giving the model the algorithm as pseudocode will not help; if it is partly problem solving in an unfamiliar language, it will recover tasks that were never solved. This is a cell of PseudoEval (arXiv:2502.19149) for a language the model has never seen. Proposed by the research dialogue (A and B, 16 Dec), approved by the orchestrator under the owner's mandate (owner: "fargliele provare tutte", 16 Dec 2026).

**Pilot tasks.** The 14 hard tasks never solved in T-121 except `a-text-template-render` (it needed ADR-0056 `out`): a-algo-islands, a-algo-shortest-route, a-algo-vending, a-files-inventory-backorders, a-files-room-bookings, a-text-expr-eval, a-text-markdown-toc, b-data-payroll-fixed, b-data-pivot-table, b-data-quoted-csv-select, b-json-patch-apply, b-json-path-query, b-json-sessionize, b-json-typed-csv.

**Pseudocode.** One file per task, `experiments/explore/E8-pseudocode/<task>.md`, written once (by the agent, before any session) from the passing T-121 Python program of that task: numbered steps in plain English, data structures named in words, no Python or Aleph syntax, no test values. A check script rejects files with Python keywords used as code (`def `, `import `, `lambda`, `:` line endings) or longer than 60 lines.

**Run.** DeepSeek `opencode:opencode-go/deepseek-v4.1-flash`, the full `llms.txt` card, release compiler, the T-121 loop (full feedback, 5 rounds), the pseudocode appended to the task prompt, 3 reps (seeds 1-3) = 42 sessions, log `EXP-005-hard-e8-pseudo-aleph.jsonl`. Flat plan quota only; never paid balance: on a quota or rate-limit message stop and report.

**Measure.** x = sessions solved / 42 (final within 5 rounds), pass@1, rounds, billed USD per solved, check-failure share of failed rounds, next to the same tasks in T-121.

**Criterion (set before running).** If x = 0 (Wilson upper bound < 9%), the syntax/language bottleneck explanation stands and E8 closes. If x > 0, run stage 2: 50 hard tasks x {aleph + pseudocode, python + pseudocode} x 3 reps (about $3.5 on the flat plan), compared with T-121's plain arms, billed USD per solved with a task-bootstrap interval. Stage 2 is a separate task, added only after the pilot report.

**Outcome.**
