---
id: E6
title: One card, many problems in the same conversation
status: building
branch: agent/loop-parens
---

**Hypothesis.** Today every problem opens a fresh conversation that starts again from the language card. A real agent works in one long session. If the model solves several problems in a row in the same conversation, with the card given once, it should reason less on later problems because it has already worked out how Aleph is written. In billed cost reasoning is 82% of an Aleph session (output-priced, while cached input is almost free), so a drop in reasoning matters more than the card it saves.

**Origin.** The owner's question of 5 Dec 2026 ("once the model has the spec, why give it again? let it solve the problems together"), and researcher B's earlier proposal to compare the same problem as first or fifth of a session.

**Work.** `humaneval_ab.py run --batch N`: problems are grouped N at a time in one conversation; the first message carries the card, the following ones only "Next problem" and the prompt; feedback rounds stay in the same conversation. Records carry `batch`, `chunk` and `position`. Offline test: the card is sent once per conversation.

**Measure.** The 30 sampled problems x aleph x 3 reps with `--batch 10` (three conversations of ten problems per rep), and in the same window 30 x 3 fresh sessions (`--batch 1`) as baseline. Python with `--batch 10` and fresh as a control, to tell a language-learning effect from a generic long-conversation effect. Report: billed cost per solved problem (DeepSeek V4.1 Flash prices: cached input 0.003, new input 0.15, reasoning and output 0.60 USD per million) and tokens per solved, pass@1 and final, and reasoning by position in the conversation (1 to 10).

**Abandon if** billed cost per solved problem in Aleph does not fall by at least 15% against fresh sessions, or problems solved within five rounds drop by more than 3 points.

**Cost.** Four runs of 90 sessions; harness change done.

## Outcome
