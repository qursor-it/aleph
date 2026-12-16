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

**Outcome.**
