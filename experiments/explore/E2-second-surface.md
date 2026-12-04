---
id: E2
title: A second surface, the same tree
status: proposed
branch: agent/explore-e2
---

**Hypothesis.** What the model reconstructs is the prefix notation without delimiters (T-100: about 62% of syntax reasoning is counting arguments of nested calls). A surface with `f(a, b)` calls and infix operators, parsed into the same canonical AST, cuts reasoning sharply.

**Work.** Prototype first, compiler later. `experiments/tools/surface/surface.py` converts the surface, line by line, into canonical prefix Aleph: calls `f(a, b)`, infix `+ - * / % == != < <= > >=` with usual precedence, `and`/`or`/`not`, `if(c, a, b)`, lambdas `lam(x, y) => E`, list literals `[a, b]`; item lines (`fn`, `ex`, `let`, `do`, `doc`, `use`, `type`) keep their structure. Because the output is prefix Aleph, checker, interpreter, C backend, examples and capabilities are unchanged and the tree is the same by construction; line numbers are preserved, so compiler feedback still points to the right line. The reverse printer (prefix to surface) uses the compiler's own parse, and every program in `tests/aph` must round-trip prefix -> surface -> prefix byte-identical. A language card for the surface. A compiler front end and a Proposed ADR come only if the path is promoted; adoption is the owner's. (Card revised 4 Dec 2026, before any run.)

**Measure.** 30 x 3 with the surface card; the harness checks and scores the code through the second front end.

**Abandon if** median reasoning per session does not fall by at least 25%: below that a second syntax is not worth its cost.

**Cost.** About two days of agent work. Language change: built and measured on its branch only.

## Outcome
