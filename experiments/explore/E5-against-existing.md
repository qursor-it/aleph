---
id: E5
title: Aleph against the languages that already exist
status: proposed
branch: agent/explore-e5
---

**Hypothesis.** On tasks that touch files and the network, Aleph beats the existing alternatives on at least one of three measures: tokens per solved task, tasks solved, accesses outside the declared permission. Its ideas (permissions in the source, mandatory examples that run, one canonical form, diagnostics for automatic repair) are a combination, not inventions: the question is whether the combination is worth a new language or is better delivered on top of a language models already know.

**Contenders.** Aleph (with the E2 surface if E2 is promoted), TypeScript on Deno with `--allow-read`/`--allow-net` permissions, Python inside the access-logging sandbox (`experiments/tools/sandbox/`, T-038), bash in the same sandbox.

**Tasks.** The EXP-002 task suite with input files, hidden tests and declared files (`experiments/tools/suite/`, format and validator exist, 5 samples). About 50 tasks are needed, written by someone who does not tune the harness (owner decision).

**Measure.** Same model, same round loop and visible feedback per language, hidden tests, sandbox log of every file and network access; tokens per solved task with paired bootstrap intervals over tasks.

**Abandon if** Aleph beats Deno on none of the three measures: then Aleph's ideas continue as a toolchain on top of an existing language, and we say so.

**Cost.** The task suite (owner decision on who writes it), installing Deno on the server (owner decision), harness support for TypeScript, then four runs of 50 x 3.

## Outcome
