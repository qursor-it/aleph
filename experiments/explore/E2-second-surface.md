---
id: E2
title: A second surface, the same tree
status: closed
branch: agent/explore-e2
---

**Hypothesis.** What the model reconstructs is the prefix notation without delimiters (T-100: about 62% of syntax reasoning is counting arguments of nested calls). A surface with `f(a, b)` calls and infix operators, parsed into the same canonical AST, cuts reasoning sharply.

**Work.** Prototype first, compiler later. `experiments/tools/surface/surface.py` converts the surface, line by line, into canonical prefix Aleph: calls `f(a, b)`, infix `+ - * / % == != < <= > >=` with usual precedence, `and`/`or`/`not`, `if(c, a, b)`, lambdas `lam(x, y) => E`, list literals `[a, b]`; item lines (`fn`, `ex`, `let`, `do`, `doc`, `use`, `type`) keep their structure. Because the output is prefix Aleph, checker, interpreter, C backend, examples and capabilities are unchanged and the tree is the same by construction; line numbers are preserved, so compiler feedback still points to the right line. The reverse printer (prefix to surface) uses the compiler's own parse, and every program in `tests/aph` must round-trip prefix -> surface -> prefix byte-identical. A language card for the surface. A compiler front end and a Proposed ADR come only if the path is promoted; adoption is the owner's. (Card revised 4 Dec 2026, before any run.)

**Measure.** 30 x 3 with the surface card; the harness checks and scores the code through the second front end.

**Abandon if** median reasoning per session does not fall by at least 25%: below that a second syntax is not worth its cost.

**Cost.** About two days of agent work. Language change: built and measured on its branch only.

## Outcome

**Run (surface arm 5 Dec 2026 ~05:00 UTC; base arm reps 1-2 and rep 3 first 7 on 5 Dec, rep 3 remaining 23 on 7 Dec 04:20-04:46 UTC).** 30 sampled problems (`experiments/devprobe/sample30.txt`) x 3 reps per arm. Surface: `experiments/devprobe/llms-surface.txt` (sha16 `541107c96a24c178`), answers converted by `experiments/tools/surface/surface.py`; base: `llms.txt` (sha16 `7b2ae6d7381731af`). Model `opencode:opencode-go/deepseek-v4.1-flash`, `--overhead 8076`, thinking on, 5 rounds, T-102 compiler (binary `target/debug/aleph`, 4 Dec 09:06; no `compiler/` commit between `d52e10a` and the resume). Logs `experiments/results/EXP-002-e2-surface.jsonl` and `EXP-002-e2-base.jsonl`: 90 sessions each. The surface log and 67 base records carry `commit=d52e10a`; the 23 resumed base records carry `commit=2e5519a` (same compiler, `llms.txt` and card). The 67 base records were committed with the E6 harness commit and not reported until now.

Raw input = input + cache read + cache write (overhead not subtracted). Net tokens/solved = (net input + output + reasoning) / final passes, as `humaneval_ab.py summary` reports it; raw in parentheses. Billed cost is the sum of each round's `usage.cost` as opencode records it.

| arm | n | pass@1 | final | rounds/session | median raw input | median reasoning | median output | tokens/solved (net) | USD/solved |
|---|---|---|---|---|---|---|---|---|---|
| surface | 90 | 77/90 = 85.6% | 89/90 = 98.9% | 1.167 | 12,252 | 3,191.5 | 274.0 | 12,016 (raw 21,544) | 0.004948 |
| base | 90 | 78/90 = 86.7% | 89/90 = 98.9% | 1.122 | 11,920 | 3,693.0 | 244.5 | 14,020 (raw 23,367) | 0.006359 |

Deltas (surface vs base, same 30 problems): first-pass -1 session, final 0; rounds +0.045; median reasoning **-13.6%** (3,191.5 vs 3,693.0); mean/total reasoning -32.3% (450,910 vs 666,352; paired per-problem -7,181 [-10,820, -3,589] tokens, 10k bootstrap); median raw input +2.8%, total raw input +3.7%; tokens/solved net -14.3% (paired -2,118 [-5,106, +739], CI crosses 0), raw -7.8%; billed cost -22.2% per solved (total $0.4403 vs $0.5660); median wall 38.0 vs 44.5 s.

Surface conversion: 8/90 first answers did not convert (`unexpected end of line` x3, `expected rparen` x2, `unterminated string`, `unexpected token 'will'`, `unexpected character "'"`); 2 more failed in a later round. All 10 recovered and finished `pass`, so a conversion failure did not cost a solved problem but added a round.

`reasoncls.py ... --lang aleph` (surface log relabelled to `aleph`, otherwise unchanged): surface 1,552,911 reasoning chars, primary syntax 25.3% (spec-lookup 16.2, examples 18.1, problem 8.4); base 2,224,391 chars, primary syntax 35.2% (spec-lookup 16.0, examples 15.0, problem 6.9). `syntaxcost.py ... --lang aleph`: surface 1,762 syntax passages / 503,505 syntax chars, nested-call-arity primary 44.2%; base 3,472 / 985,034, nested-call-arity 64.2%. The surface roughly halved syntax reasoning and cut total reasoning by a third.

**Abandon criterion checked.** The card's rule is "abandon if median reasoning per session does not fall by at least 25%". Median reasoning fell 13.6% (3,191.5 vs 3,693.0), below 25%, so under its own criterion E2 is to be abandoned, even though total/mean reasoning fell 32% and billed cost fell 22%. Status and closing left to the orchestrator.

**Closed (orchestrator, 7 Dec 2026).** Abandoned under the card's own pre-registered criterion: median reasoning per session -13.6%, bar -25%. Numbers re-checked from the two logs. Recorded for later, not as a rescue: the paired bootstrap over the 30 problems (10,000 resamples) gives total reasoning -32.3% [-43.4%, -20.0%] and billed USD per solved -22.2% [-31.2%, -11.2%], same final pass (89/90 both). The cost gain comes from the long sessions, not the typical one. If the surface comes back, it comes back as a new card with a cost criterion written before the run.
