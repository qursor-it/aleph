---
id: E9
title: Is the value in the language or in the card? (Racket control)
status: building
branch: agent/loop-parens
---

**Question.** Aleph with its card is close to Python on HumanEval for Claude Haiku (451 vs 457 of 468 final) at 4.29x the list cost. If an existing low-resource language with a card of the same size does as well as Aleph, the value is in the card, not in the new language. Racket is low-resource in training data (MultiPL-E, arXiv:2208.08227) and has an established HumanEval translation. Proposed by the research dialogue, approved by the orchestrator under the owner's mandate (16 Dec 2026).

**Problems.** MultiPL-E `humaneval-rkt` (161 problems, `experiments/benchmarks/humaneval/racket/humaneval-rkt.jsonl`, downloaded by the orchestrator from the Hugging Face dataset `nuprl/MultiPL-E`), restricted to the 156 problems of the Aleph set so all arms match. Hidden tests are the MultiPL-E rackunit tests, read only programmatically.

**Card.** `experiments/explore/E9-racket-card.txt`: a Racket card written by the agent with the same structure as `llms.txt` (what to write, the subset to use, worked examples on problems outside HumanEval, error-repair hints) and within 10% of its size in tokens. Frozen before any session.

**Run.** Claude Haiku 5.5 via the subscription (`claude:claude-haiku-5-5`), the C1 loop (full feedback, 5 rounds), Racket 9.3 at `~/opt/racket/bin/racket` (installed by the orchestrator), per-test timeout as for Python. Arms: Racket without card (rep 1 first), then Racket with card, 3 reps each = 936 sessions. Logs `EXP-005-e9-haiku55-racket-{nocard,card}-r{1,2,3}.jsonl`. Baselines: the existing C1 Haiku Aleph and Python logs (same model, same week). On a usage-limit message stop and report; no retry loop.

**Measure.** Per arm: pass@1, final, rounds, list USD per solved (`list_cost_usd`), ratio to Python and to Aleph with a paired task-bootstrap interval (problems x reps).

**Criterion (set before running).** "The card carries the value" if Racket+card final is within 3 points of Aleph and its list USD per solved is not higher than Aleph's (upper interval bound <= 1.10x Aleph). "The language carries value" if Aleph beats Racket+card on USD per solved with an interval excluding 1. Otherwise inconclusive. Racket without card is the floor that shows how much the card adds.

**Outcome.** (2026-12-17T23:28 UTC, agent; six logs `experiments/results/EXP-005-e9-haiku55-racket-{nocard,card}-r{1,2,3}.jsonl`, 936 sessions, 156 problems each, reps 1-3, `claude:claude-haiku-5-5`, Racket 9.3, 0 errors/retries, no rate limit, no duplicates; all `commit=63de124`, `overhead=1987`; card runs `llms_sha256=956209c45b22c0b7`, no-card runs `llms_sha256=null`, `no_card=true`; report `experiments/tools/e9/report.py`, `.agent-tmp/t146-e9-report.md`.)

| arm | n | pass@1 | final | rounds (mean) | tokens/solved | list USD total | list USD/solved |
|---|---|---|---|---|---|---|---|
| Racket no card | 468 | 452/468 (96.6%) | 449/468 (95.9%) | 512 (1.09) | 1,243 | $0.3211 | $0.000715 |
| Racket + card | 468 | 456/468 (97.4%) | 452/468 (96.6%) | 515 (1.10) | 5,271 | $0.4712 | $0.001043 |
| Haiku Aleph (C1 r1-3) | 468 | 431/468 (92.1%) | 451/468 (96.4%) | 495 (1.06) | 8,257 | $1.4291 | $0.003169 |
| Haiku Python (C1 r1-3) | 468 | 459/468 (98.1%) | 457/468 (97.6%) | 488 (1.04) | 750 | $0.3376 | $0.000739 |

Per rep (pass@1 / final / rounds / tokens per solved / list USD per solved): no-card r1 151/156 / 149/156 / 170 / 1,270 / $0.001047; r2 150/156 / 148/156 / 171 / 1,252 / $0.000548; r3 151/156 / 152/156 / 171 / 1,209 / $0.000552. Card r1 150/156 / 150/156 / 173 / 5,433 / $0.001916; r2 153/156 / 152/156 / 171 / 5,130 / $0.000521; r3 153/156 / 150/156 / 171 / 5,252 / $0.000698.

Paired task bootstrap (156 problems x 3 reps, 10,000 resamples, seed 0): Racket+card vs Aleph list USD/solved ratio 0.329 [0.254, 0.435], tokens/solved 0.638 [0.554, 0.742], pass@1 gap +5.3 pts [+2.4, +8.6], final gap +0.2 pts [-2.1, +2.6]; Racket+card vs Python USD/solved 1.411 [1.093, 1.878], final gap -1.1 pts [-3.6, +1.3]; Racket no-card vs Aleph USD/solved 0.226 [0.161, 0.325], final gap -0.4 pts [-3.0, +1.9]; Racket no-card vs Python USD/solved 0.968 [0.676, 1.404], final gap -1.7 pts [-4.5, +0.8]; Racket+card vs Racket no-card USD/solved 1.458 [1.309, 1.637], tokens 4.239 [3.465, 5.272], final gap +0.6 pts [-0.2, +1.7].

Criterion: Racket+card final is within 3 points of Aleph (+0.21 pts) and its list USD/solved ratio upper bound is 0.435 <= 1.10x Aleph, so by the literal rule **"the card carries the value"**; "the language carries the value" is false (Aleph is ~3x more expensive per solved). The no-card floor qualifies the reading: Racket without card already matches Aleph and Python on final pass at Python-like list cost, and the card adds +0.6 pts (inside noise) at 1.46x USD/solved and 4.24x tokens. Status left to the orchestrator.

**Orchestrator verdict (18 Dec 2026).** Numbers recomputed independently from the six E9 logs and the C1 Haiku logs (156 common problems x 3 reps, list USD = sum of per-round `usage.cost`, paired task bootstrap 5,000 resamples, seed 0): Racket+card / Aleph 0.329 [0.255, 0.435], Racket no-card / Aleph 0.226 [0.162, 0.323], Racket no-card / Python 0.968 [0.676, 1.396], Aleph / Python 4.29 [3.61, 5.04]; finals Aleph 451, Racket+card 452, Racket no-card 449, Python 457 of 468. Same as T-146. The card's literal rule fires ("the card carries the value"), but the rule did not foresee the no-card floor matching Aleph: the card adds +0.6 points (inside noise) at 1.46x the cost. The honest reading is that neither Aleph's language nor its card is the source of value here: an existing low-resource language that Haiku already knows reaches the same correctness with no card at Python-like cost, and Aleph costs about 4.4x that. On HumanEval, for Claude Haiku 5.5, a new language is not the cheaper path. Closed.

**Orchestrator correction (18 Dec 2026, cost basis).** Claude Code's `total_cost_usd` is cumulative within a `--resume` session, so `humaneval_ab.py` records a running total per round and summing `rounds[].usage.cost` double-counts earlier rounds (verified: a fit of round-1 costs on tokens is exact, and every later round equals the previous round's cost plus its own tokens priced the same way). Recomputed with the last round's cost per session: list USD/solved Aleph $0.00296, Racket+card $0.000853, Racket no-card $0.000572, Python $0.000667; Racket+card/Aleph 0.288 [0.250, 0.329], no-card/Aleph 0.193 [0.163, 0.231], no-card/Python 0.848 [0.738, 0.999], card/no-card 1.491 [1.393, 1.590] (paired task bootstrap, 2,000 resamples). The criterion and the verdict are unchanged. Tokens and correctness were never affected.
