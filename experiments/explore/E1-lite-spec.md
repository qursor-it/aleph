---
id: E1
title: Lite language card
status: building
branch: agent/explore-e1
---

**Hypothesis.** A card that leaves to the formatter and the compiler the rules they already check makes the model reason less; the compiler's feedback over five rounds recovers the problems it loses.

**Evidence so far.** Pilot of 18 Nov (`experiments/pilot/probe/runs/2026-11-18c-NOTES.md`, 10 problems, one shot, v0.1): an 890-token card cut median reasoning from 3,334 to 1,010 tokens; solved 7/9 against 7/8. Every new failure was a compile error the compiler names exactly. Never measured with feedback rounds.

**Work.** `experiments/devprobe/llms-lite2.txt`: the current `llms.txt` (v0.2, with the parentheses paragraph and examples of T-105 if those are confirmed, else without) minus what `aleph fmt` and `aleph check` enforce: canonical order, formatting, diagnostics table, canonical-form and CLI sections. Keep syntax, types, builtins with arity, capabilities, semantics that change results. Every Aleph line passes `aleph check`. Report size in `aleph tokens`.

**Measure.** 30 x 3 with `--llms experiments/devprobe/llms-lite2.txt` against a same-window baseline.

**Abandon if** problems solved within five rounds drop by more than 3 points, or tokens per solved problem do not fall by at least 10%.

**Cost.** Writing the card, one 90-session run (~2 h) plus its baseline.

## Outcome
