---
id: E2
title: A second surface, the same tree
status: proposed
branch: agent/explore-e2
---

**Hypothesis.** What the model reconstructs is the prefix notation without delimiters (T-100: about 62% of syntax reasoning is counting arguments of nested calls). A surface with `f(a, b)` calls and infix operators, parsed into the same canonical AST, cuts reasoning sharply.

**Work.** A second front end (`.aphx` or a `--surface c` flag) that parses calls `f(a, b)`, infix `+ - * / % < <= > >= == !=` with usual precedence, `if c then a else b` or `if(c, a, b)`, into the existing AST: checker, interpreter, C backend, examples and capabilities unchanged. `aleph fmt --surface prefix` prints the canonical prefix text, so stored programs keep one canonical form. Golden tests: every program in `tests/aph` round-trips prefix -> surface -> prefix byte-identical. A language card for the surface. Proposed ADR; adoption is the owner's.

**Measure.** 30 x 3 with the surface card; the harness checks and scores the code through the second front end.

**Abandon if** median reasoning per session does not fall by at least 25%: below that a second syntax is not worth its cost.

**Cost.** About two days of agent work. Language change: built and measured on its branch only.

## Outcome
