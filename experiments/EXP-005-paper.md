---
id: EXP-005
title: Learning an unseen language from a card — evidence for the paper
status: approved
question: Does a model that never saw Aleph reach parity with Python from a ~2,000-token card plus compiler feedback, across models, and what does the novelty cost?
owner: Bernardo Manfriani
updated: 2026-12-05
---

# EXP-005 · Learning an unseen language from a card

## Question

EXP-002 (first phase) found, for one model: final pass 96.8% in Aleph against 98.3% in Python, pass@1 85.0% against 99.4%, and about 8.4x the tokens per solved problem, almost all of it reasoning. A paper needs the same claims to hold across models, a control that shows the model really did not know Aleph, ablations that say *which* part of the setup produces the parity, and at least one benchmark harder than HumanEval. EXP-005 adds only what EXP-002 and the explorations do not already measure.

## Hypotheses

- **H5.1 (unseen)**: without the card (`--llms experiments/devprobe/llms-none.txt`, empty), pass@1 in Aleph is under 10%. If it is higher, "never seen" is false and the paper cannot use it.
- **H5.2 (parity across models)**: for each of at least 3 models, final pass in Aleph is at most 5 points below Python on the 156 problems.
- **H5.3 (cost across models)**: for each model, tokens per solved problem in Aleph is above Python, with a paired bootstrap interval that excludes 1x. (The paper's thesis is the cost of novelty; this is expected to hold.)
- **H5.4 (feedback)**: with `--feedback bare` (the model is told only that the visible check failed), final pass in Aleph falls by at least 5 points against full diagnostics. Python gets the same ablation, so the effect is Aleph-specific only if the Aleph drop is larger.
- **H5.5 (shown, not allowed)**: measured by T-108..T-112 (full P2 confirmation, EXP-002). EXP-005 reuses those logs and adds no run.
- **H5.6 (harder tasks)**: on the harder suite, the final-pass gap Aleph − Python is at most 10 points.

## Setup

- **Compiler and card**: the frozen compiler and `llms.txt` of the run window, recorded per record (`commit`, `llms_sha256`).
- **Runner**: `experiments/tools/harness/humaneval_ab.py`, unchanged loop (5 rounds, visible feedback only, hidden scoring). New option `--feedback bare` (EXP-005 only).
- **Models** (owner picks from `opencode models opencode-go`): DeepSeek v4.1 flash (existing logs), Qwen 3.8 Max, and at least one more, preferably one without visible reasoning, so the cost result is not a property of thinking models.
- **Benchmarks**:
  1. HumanEval, 156 problems (existing translation).
  2. **Harder suite**: the EXP-002 task suite with input files, hidden tests and declared files (`experiments/tools/suite/`, format and validator exist, 5 samples). 50 tasks are needed; who writes them is an owner decision (see Decisions). Same suite as exploration E5, so one set of tasks serves both.
- **Repetitions**: 3 per problem, language, model and condition.

## Conditions and runs

| ID | What | Model(s) | Lang | Size | Log |
|---|---|---|---|---|---|
| C0 | no card | DeepSeek | aleph | 156 x 1 rep | `EXP-005-nocard-r1.jsonl` |
| C1 | full setup | each new model | aleph, python | 156 x 3 reps | `EXP-005-<model>-<lang>-r<N>.jsonl` |
| C2 | bare feedback | DeepSeek | aleph, python | 156 x 3 reps | `EXP-005-bare-<lang>-r<N>.jsonl` |
| C3 | harder suite | DeepSeek + 1 model | aleph, python | 50 x 3 reps | after the suite exists |

DeepSeek full-setup logs come from EXP-002 (`EXP-002-humaneval.jsonl`, `EXP-002-full-base-r*.jsonl`). C0 runs first: if H5.1 fails, stop and report.

Commands (one per run, from the repository root, wrapped in `timeout 13000`):

```sh
R=experiments/tools/harness/humaneval_ab.py
# C0
python3 $R run --model opencode:opencode-go/deepseek-v4.1-flash --lang aleph --rep 1 \
  --llms experiments/devprobe/llms-none.txt --out experiments/results/EXP-005-nocard-r1.jsonl
# C1, for MODEL in the owner's list, LANG in aleph python, N in 1 2 3
python3 $R run --model opencode:opencode-go/MODEL --lang LANG --rep N \
  --out experiments/results/EXP-005-MODEL-LANG-rN.jsonl
# C2, LANG in aleph python, N in 1 2 3
python3 $R run --model opencode:opencode-go/deepseek-v4.1-flash --lang LANG --rep N --feedback bare \
  --out experiments/results/EXP-005-bare-LANG-rN.jsonl
# metrics on a pair of logs
cat A.jsonl B.jsonl > /tmp/pair.jsonl && python3 $R metrics /tmp/pair.jsonl
```

## Metrics

As EXP-002: pass@1 (round 1, hidden tests), final pass (within 5 rounds), rounds per session, tokens per solved problem (raw input + output + reasoning, calibrated overhead subtracted), median reasoning tokens per session. Paired bootstrap over problems, 10,000 resamples, 95% intervals.

## Analysis

One table per hypothesis. For H5.2/H5.3, one row per model. For H5.4, the difference-in-differences (Aleph drop − Python drop) with its interval. No pooling across run windows for token counts (the service overhead changes between days, see EXP-002 T-101).

## Success criterion and decision

The paper is written if H5.1 and H5.2 hold. Its thesis is H5.3 whatever the result; H5.4–H5.6 are reported as they come, failures included.

## Cost and limits

OpenCode Go is flat-fee. Sizes: C0 156 sessions; C1 936 sessions per model; C2 936 sessions; C3 300 per model. Every run is resumable and fits in one 4-hour window if split by rep.

## Tools to build

- `--feedback bare` in `humaneval_ab.py` — built (offline test `test_bare_feedback_withholds_the_check_output`).
- `experiments/devprobe/llms-none.txt` — empty card for C0.
- Harder suite runner: `harness.py run-suite` with the `opencode:` backend — built (see `experiments/tools/harness/README.md`, "Whole suite").

## Threats to validity

- HumanEval is in every model's training data: the model may recall the *algorithm* in Python. This helps both arms equally and isolates the language, but it overstates absolute pass rates. C3 is the answer.
- Aleph is public since November 2026: models trained after that may have seen it. C0 checks this per model; run C0 again for each new model with a later training cut-off.
- The card and the language were tuned on DeepSeek (dev probes, variants A/B/P/P2). New models are the out-of-sample test; say so in the paper.
- Bare feedback still reveals pass/fail of visible examples, so it is not "no feedback". `--rounds 1` is the no-feedback point and already exists as pass@1.

## Decisions (owner)

1. Approve the protocol (status `draft` → `approved`).
2. Which models for C1 (names exactly as `opencode models opencode-go` prints them).
3. Who writes the 50 harder tasks: the owner, a person outside the project, or an agent that does not touch the harness or the card.

## Amendments

- **2026-12-05, approved under the owner's delegation** (the owner told the orchestrator in session to decide and proceed). Decisions:
  - **Status** `draft` → `approved`. Hypotheses, Metrics and Success criterion unchanged.
  - **Models for C1**: `opencode:opencode-go/qwen3.8-max` (already used on 30 problems in T-099), `opencode:opencode-go/kimi-k3`, `opencode:opencode-go/claude-haiku-5-5` (another model family; its C0 matters most). Names as models.dev lists the `opencode-go` provider on 5 Dec 2026; if one is not served, skip it and say so in the inbox.
  - **Harder suite (C3)**: not decided here; C0-C2 run first.
  - **Task ids**: T-116 was taken by a harness fix, so the EXP-005 tasks are T-117..T-120.
  - **Note from T-108** (full P2 rep 1, 156 problems): tokens/solved -1.5% against base, reasoning -23%. H5.5 is therefore not confirmed on tokens/solved at rep 1; reps 2-3 decide.
- **2026-12-05, orchestrator, under the same delegation.** C3 decided and prepared:
  - **Who wrote the tasks**: two agent sessions (Claude Opus 5.5) that read only the suite format and the 5 EXP-002 samples, never the harness, `llms.txt`, the spec or any Aleph code. Each task has a Python reference that produced its expected outputs; no Aleph reference (so nothing was tuned on Aleph). Suite: `experiments/tasks/EXP-005-hard/`, 50 tasks (`a-*` text/files/algorithm, `b-*` data/json). Scope limits given to the writers: arguments and files only (no stdin), integers only, ASCII, exact JSON layout.
  - **Runner**: `harness.py run-suite`. Its feedback includes the failing tests (EXP-002 original design), unlike the HumanEval runner: H5.6 compares Aleph and Python under the same feedback, so the comparison is fair; absolute final-pass numbers are not comparable with HumanEval's.
  - **Conditions**: `python` and `aleph-llms`, DeepSeek v4.1 flash and Qwen 3.8 Max, 3 reps.
- **2026-12-05, proposed by agent** (DeepSeek v4.1 flash high, opencode-go; T-117). C0 as written (156 problems, unchanged 5-round loop) does not fit one iteration. Measured on 8/156 sessions: a model with no card uses all 5 rounds every time, median wall 439 s/session, so 156 x 5 rounds is roughly 20-25 h. Since H5.1 is defined on pass@1 (round 1, hidden) and this protocol itself names `--rounds 1` "the pass@1 point", running C0 with `--rounds 1` measures H5.1 exactly in ~3-4 h; the separate "final pass within 5 rounds" column is then not measured (it equals pass@1 by construction). Agent stopped C0 at 8/156 and left `EXP-005-nocard-r1.jsonl` resumable; the orchestrator decides between `--rounds 1`, a 5-round sample, or completing the 5-round run across iterations. No hypothesis, metric or success criterion is changed here.
- **2026-12-05 19:30, owner.** C0 sizing decided: option (a), `--rounds 1` on all 156 problems, log `EXP-005-nocard-r1-rounds1.jsonl`. H5.1 is defined on pass@1, so this measures it exactly; the 5-round final-pass column for C0 is not measured. The 8-session 5-round log stays as raw data, reported apart.

- **2026-12-15, orchestrator** (Claude Opus 5.5, under the 20 Nov delegation). **Model-version confound in C3 (T-121).** On 14 Dec 2026 DeepSeek released V4.1-Flash-1214 and opencode-go serves it under the same id `opencode-go/deepseek-v4.1-flash`; the logs do not record the model version. In `EXP-005-hard-deepseek-aleph.jsonl` the first 53 sessions (rep 1, 50/50, and 3 of rep 2; run 9-10 Dec) are the earlier version, the other 97 (from 14 Dec 00:07 UTC) probably 1214; the whole `python` arm (started 15 Dec) is post-1214. Consequences, fixed before the python arm finishes:
  - H5.6 is reported twice: on all 3 reps (as planned) and on reps 2-3 only, where both arms ran on the same model version (aleph rep 2 is 47/50 post-1214; its 3 earlier sessions are listed). If the two disagree in direction, the result is reported as version-sensitive, not as a finding.
  - Within the aleph arm, rep 1 vs rep 2 (paired by task) is the only version contrast and is confounded with the rep; at 150 sessions it shows 10 tasks solved only in rep 1 and 6 only in rep 2 (McNemar p ≈ 0.45), and rep 2 vs rep 3 9 vs 9. No version effect is claimed.
  - Earlier experiments (E1, E2, E6, C0-C2 logs) all predate 1214; any comparison with them names the version break.
  - T-121's aleph records carry neither `commit` nor `llms_sha256` (required by Setup); T-134 adds them (plus `dirty` and `aleph_sha256`) for every record from 15 Dec on. For the earlier records the compiler and card are identified from the loop commits and the hand-computed binary hash in T-121's notes.
  No hypothesis, metric or success criterion is changed.
- **2026-12-16, owner** (in session with the orchestrator). **C1 models changed**: Claude Haiku 5.5 and Claude Sonnet 5.5 through the owner's Claude subscription (Claude Code CLI, `humaneval_ab.py --model claude:claude-haiku-5-5` / `claude:claude-sonnet-5-5`), replacing `opencode-go/qwen3.8-max` and `opencode-go/kimi-k3`; no paid balance is ever enabled. Cost for these models is the CLI's `total_cost_usd` (Anthropic list price, cache writes included), reported next to tokens with its basis; it is not comparable cent-for-cent with DeepSeek's billed USD, only as a per-model Aleph/Python ratio. Neither model is a "no visible reasoning" model (both think), so the Setup's wish for a non-thinking model stays unmet. Order and sizing in T-120 (C0 and rep 1 first; reps 2-3 after the subscription limits are checked). ADR-0056 (`out`) accepted the same day. Hypotheses, Metrics and Success criterion unchanged.
