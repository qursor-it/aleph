---
id: E1
title: Lite language card
status: running
branch: agent/explore-e1
---

**Hypothesis.** A card that leaves to the formatter and the compiler the rules they already check makes the model reason less; the compiler's feedback over five rounds recovers the problems it loses.

**Evidence so far.** Pilot of 18 Nov (`experiments/pilot/probe/runs/2026-11-18c-NOTES.md`, 10 problems, one shot, v0.1): an 890-token card cut median reasoning from 3,334 to 1,010 tokens; solved 7/9 against 7/8. Every new failure was a compile error the compiler names exactly. Never measured with feedback rounds.

**Work.** `experiments/devprobe/llms-lite2.txt`: the current `llms.txt` (v0.2, with the parentheses paragraph and examples of T-105 if those are confirmed, else without) minus what `aleph fmt` and `aleph check` enforce: canonical order, formatting, diagnostics table, canonical-form and CLI sections. Keep syntax, types, builtins with arity, capabilities, semantics that change results. Every Aleph line passes `aleph check`. Report size in `aleph tokens`.

**Measure.** 30 x 3 with `--llms experiments/devprobe/llms-lite2.txt` against a same-window baseline.

**Abandon if** problems solved within five rounds drop by more than 3 points, or tokens per solved problem do not fall by at least 10%.

**Cost.** Writing the card, one 90-session run (~2 h) plus its baseline.

## Outcome

**Run (5 Dec 2026, 22:23–01:33 UTC).** 30 sampled problems (`experiments/devprobe/sample30.txt`) x aleph x 3 reps, alternating arms per rep: lite `experiments/devprobe/llms-lite2.txt` (4971 chars, sha16 `0d4246d100e217b1`, 1243 `aleph tokens` per the prep commit) and base `llms.txt` (8315 chars, sha16 `7b2ae6d7381731af`, 2079 tokens). Model `opencode:opencode-go/deepseek-v4.1-flash`, `--overhead 8076`, `--thinking` on, T-102 compiler (binary `target/debug/aleph`, 09:06). Logs `experiments/results/EXP-002-e1-lite.jsonl` and `EXP-002-e1-base.jsonl`: 90 sessions each (114 and 96 rounds), 0 errors, 0 empty reasoning. The leading branch advanced `8d411b9`→`511bb7c` mid-run (docs/plans only); `compiler/`, `llms.txt`, the lite card and `sample30.txt` are unchanged, so the records split between commits `8d411b9` and `511bb7c` but share one compiler.

Raw input = input + cache read + cache write (overhead not subtracted). Net tokens/solved = (net input + output + reasoning) / final passes, as the harness `metrics` reports it; raw tokens/solved in parentheses.

| arm | n | pass@1 | final | rounds/session | median raw input | median reasoning | median output | tokens/solved (net) |
|---|---|---|---|---|---|---|---|---|
| lite | 90 | 69/90 = 76.7% | 90/90 = 100% | 1.267 | 10,708 | 3,870.5 | 289.5 | 15,597 (raw 26,365) |
| base | 90 | 86/90 = 95.6% | 90/90 = 100% | 1.067 | 11,920 | 4,146.5 | 240.0 | 11,459 (raw 20,253) |

Deltas (lite vs base, same 30 problems): first-pass −17 sessions (−18.9 pts), final 0, rounds +0.20, median reasoning +27.2% (net median per session 5442 vs 4278), total reasoning +15.4% (661,273 vs 572,892), median raw input −10.2% (the smaller card does cut the spec), tokens/solved **+36.1% net / +30.2% raw**. The extra rounds from the first-pass losses cost more input, output and reasoning than the smaller card saves.

`reasoncls.py ... --lang aleph`: lite 2,227,603 reasoning chars, primary syntax 41.0% (spec-lookup 12.7, examples 12.8, problem 7.4); base 1,920,758 chars, primary syntax 35.1% (spec-lookup 15.8, examples 15.8, problem 7.3). The smaller card did not reduce syntax reasoning; it raised total reasoning.

**Abandon criterion checked.** The card's rule is "abandon if problems solved within five rounds drop by more than 3 points, or tokens per solved problem do not fall by at least 10%." Within five rounds both arms solve 100%, so the first clause does not fire; tokens/solved rose ~36% instead of falling 10%, so the second clause fires. Under the card's own criterion E1 is abandoned: the 18 Nov single-shot reasoning drop did not survive feedback rounds, and the missing diagnostics/canonical-form examples raise first-round compile errors (17 extra sessions needing a second answer) enough to make the small card cost more per solved problem.
