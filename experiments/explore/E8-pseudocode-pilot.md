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

**Outcome.** (2026-12-17T20:49 UTC, agent; log `experiments/results/EXP-005-hard-e8-pseudo-aleph.jsonl`, 240 records, 42/42 sessions, 198 rounds + 42 summaries, no errors/retries/stopped, no quota or rate-limit message, no duplicates; release binary `702993a4c8ce6f37`, card `9632b5154fe9be7c`, `dirty=false`; all 42 `prompt_extra_sha256` match `experiments/explore/E8-pseudocode/<task>.md`.)

- x = final solved 6/42 (14.3%, Wilson 95% CI [6.7%, 27.8%]): `a-text-markdown-toc` reps 1, 2, 3 (3, 5, 2 rounds), `a-algo-islands` rep 2 (4 rounds), `a-algo-vending` rep 3 (2 rounds), `a-files-room-bookings` rep 3 (2 rounds) — 4 distinct tasks. Per rep: r1 1/14, r2 2/14, r3 3/14.
- pass@1 0/42 (0.0%); rounds 198 (4.71/session); `check_ok` 41/198 (20.7%); of 192 failed rounds 154 failed the static check (80.2%); tokens new 5,727,695 + cached 59,935,893 + output 139,629 + reasoning 2,581,654 = 68,384,871 (11,397,479 per solved); billed USD $0 flat plan (opencode `list_cost_usd` $2.6717 raw, $0.4453 per solved); model wall 65,158.0 s (1,551.4 s/session).
- Diagnostic census of the 157 `check_ok` false rounds (`experiments/tools/diagcensus`, release binary): first code L002 74, P001 70, F001 11, P002 1, T005 1; top first diagnostics P001 expected arrow `()` 28, L002 invalid token `{` 21, L002 `:` 17, P001 expected type `""` 5, F001 not in canonical form 4.
- Same 14 tasks in T-121 (`experiments/results/EXP-005-hard-deepseek-aleph.jsonl`): final 0/42, pass@1 0/42, 210 rounds, `check_ok` 44/210 (21.0%), 166/210 failed rounds fail check (79.0%), 85,697,778 tokens, wall 70,496.1 s; diagnostic first codes L002 75, P001 73, F001 11, P003 6, P002 1. The pseudocode arm recovers 6 sessions that the plain arm never solved (T-121: 0/3 on all 14 tasks) while using 20.2% fewer tokens (68,384,871 vs 85,697,778) and 7.6% less model wall time; the check-failure share of failed rounds is unchanged (80.2% vs 79.0%) so the recovered sessions come from better problem solving once syntax is partially known, not from fewer syntax errors.
- Criterion: x = 6 > 0 (Wilson upper bound 27.8%, above 9%), so the pilot does NOT close; stage 2 is triggered and NOT started here (separate tasks T-147 for the 36 remaining pseudocode files and T-148 for the stage 2 run, added to `TASKS.md`).
