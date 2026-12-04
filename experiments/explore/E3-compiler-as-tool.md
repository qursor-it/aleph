---
id: E3
title: The compiler as a tool while reasoning
status: proposed
branch: agent/explore-e3
---

**Hypothesis.** The model guesses in its head how a line will parse. If it can ask the compiler during the session (check a draft, see the parse as a bracketed tree), it reasons less and fails less on the first answer.

**Work.** A harness condition where the model has two tools: `check` (runs `aleph check --json` on a draft) and `parse` (prints the draft with every call bracketed). Tool calls and their tokens are logged separately. First verify that `opencode run` with a custom agent can expose these tools and report their usage; if it cannot, report that and close the path.

**Measure.** 30 x 3 against a same-window baseline; tokens include every tool call and result.

**Abandon if** total tokens per solved problem, tool traffic included, do not fall by at least 15%.

**Cost.** Moderate; no language change.

## Outcome
