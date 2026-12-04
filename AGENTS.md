# AGENTS.md — rules for agents working on Aleph

You are building **Aleph**, a programming language for AI agents. Read this file fully at the start of every session. You have no memory between sessions: the only memory is the repository (`TASKS.md`, `PROGRESS.md`, `adr/`, git history).

## Sources of truth (in priority order)

1. `spec/SPEC.md` and `spec/grammar.ebnf` — what the language is.
2. `adr/*.md` with status Accepted — why, and constraints you must respect.
3. `TASKS.md` — what to do next.
4. `docs/` — background (design document PDF). Informational only.

If the spec is silent or ambiguous: make the smallest reasonable decision, write it as a new ADR with status `Proposed` (next free number), implement it, and note it in `PROGRESS.md`. Never silently change an Accepted ADR or the spec semantics; if you think one is wrong, write a Proposed ADR that supersedes it and continue with the current rule.

## Repository layout

```
compiler/      Rust crate `alephc`, binary `aleph`
  src/lexer.rs parser.rs ast.rs printer.rs check.rs interp.rs diag.rs cgen.rs explain.rs main.rs
  tests/       integration tests
tlon/          runtime: arena allocator + builtins in C (used by the C backend)
tests/aph/     golden programs: NAME.aph + NAME.out (expected stdout) or NAME.diag (expected JSON diagnostics)
bench/         benchmark tasks
corpus/        Orbis output (verified programs) — only in orbis mode
experiments/   experiment protocols (EXP-NNN-*.md), tools/ and results/ — see Experiments below
spec/ adr/ docs/ loop/
```

Create directories as tasks require. Keep the compiler a single Cargo crate until a task says otherwise.

## Engineering rules

- Language: Rust (stable), edition 2021. No dependencies except: `serde`, `serde_json` (diagnostics/AST JSON), and dev-dependencies `insta` or plain golden files. Ask (via a Proposed ADR) before adding any other crate.
- Tests first: for each feature add golden tests in `tests/aph/` and unit tests. A task is done only when its tests pass.
- Before every commit run, and fix until all pass:
  `cargo fmt --all`, `cargo clippy --all-targets -- -D warnings`, `cargo test --all`.
- Never delete, skip or weaken a test to make it pass. If a test is wrong per the spec, fix the test and explain in the commit.
- Determinism: same input → byte-identical output (diagnostics, printer, codegen).
- Diagnostics are JSON objects per SPEC §9. No prose error messages to stdout.
- Every AST node has a stable id (`n0`, `n1`, … in pre-order) used by diagnostics and `aleph ast`.
- Keep functions small and code boring. Correctness over cleverness.

## Work loop (one session)

1. Read `AGENTS.md`, the last ~60 lines of `PROGRESS.md`, and `TASKS.md`.
2. Run `cargo test --all` (if the crate exists). If the tree is red, fixing it is the task.
3. Take the first task marked `- [ ]` that is not `BLOCKED`. Do one task (two if both are tiny).
4. Read the spec sections and ADRs that the task references.
5. Write tests, implement, run the checks.
6. Mark the task `- [x]` in `TASKS.md`. If you discovered new work, add tasks at the right place with the next free id.
7. Append an entry to `PROGRESS.md` (format below).
8. Commit (format below). Then stop the session.

If you fail on the same task for 2 sessions (check `PROGRESS.md`), mark it `BLOCKED: <reason>` in `TASKS.md`, log it, commit, and move to the next task.

## Experiments

`experiments/` holds the protocols that test Aleph's claims (see `experiments/README.md`). Each protocol has a `status` in its front matter: `draft`, `approved`, `running`, `done` or `abandoned`.

- A task that names an experiment (`— EXP-NNN`) may be taken only when that protocol's status is `approved`. If it is not, skip the task and take the next one; do not mark it BLOCKED.
- You build the tools an approved protocol lists under "Tools to build": harnesses, task suites, parsers, counters, reports. Tests first, as for the compiler.
- You run an experiment only when a task says so (it names the experiment and the word `run`). Use the runner, model and size the task gives; by default `experiments/tools/harness/humaneval_ab.py` with `opencode:opencode-go/deepseek-v4.1-flash` (OpenCode Go, flat fee). One run at a time. No other model service, no downloads, no GPU jobs, no other spending. Tools still run offline in their tests, with fixtures.
- A run must fit in one iteration (4 hours at most): size it with `--limit`/`--only`, write logs that can be resumed, and split bigger runs into several tasks. Wrap every run in `timeout`. If the model service fails 3 times in a row, stop the run, report it in the inbox and end the session.
- You never change a protocol's `status`, its Hypotheses, Metrics or Success criterion. In `experiments/results/` you add new raw logs and data files named by the task; you never edit or delete existing files there and never write verdicts on hypotheses: the orchestrator judges results and writes `EXP-NNN.json`. If a protocol is wrong or cannot be built as written, say so in `PROGRESS.md` and in a note at the end of the protocol under **Amendments**, marked `proposed by agent`.
- Never write in `experiments/pilot/sessions/`: pilot sessions are added by people only.
- Experiment tools live in `experiments/tools/`, in Rust inside the workspace or in Python 3 with the standard library only. Any other dependency needs a Proposed ADR first.

## Reports to the orchestrator (inbox)

An orchestrator (Claude) reviews this loop's work: it reads `inbox/`, judges results, updates the Aleph site and blog, and adds the next tasks. You never edit the site or the blog.

After every task that produces numbers, finds something unexpected or needs a decision, write `inbox/YYYY-MM-DDTHH-MM-T-NNN.md` (UTC, from `date -u`) and commit it with the task:

```
# T-NNN <title> — done|partial|blocked
- What was run: command, model, problems, log path
- Numbers: the table, each with the file it comes from
- Anomalies: failures, retries, anything that looks wrong
- Decision needed: yes/no, and the question
- Next: what you would do next and why
```

Numbers only from files you produced in this task; never estimate. A decision you cannot make (language change, budget, data download) goes in the report and you move to the next task that does not depend on it.

## Blog notes (owner, 4 Dec 2026)

When you find something worth telling (a surprising number, an instructive mistake including your own, a problem solved unexpectedly, a change of mind about a design choice), write a short post in Italian as `blog/YYYY-MM-DD-HHMM-slug.md` and commit it with the task. Write it even if it may be discarded. Front matter: `title`, `date`, `task`. Then 200-500 words: what happened, how we got there, what it means. Plain words, no unexplained codes or task ids in the text; every number comes from a file or command you name at the end under `Fonti:`. No secrets or personal data. The orchestrator selects and fact-checks; the owner approves publication.

## PROGRESS.md entry format

```
## 2026-11-12T03:14 T-007 done|partial|blocked
- what changed (files, features)
- tests: N passed
- decisions: ADR-00NN (if any)
- next: what the next session should know
```

## Commit format (agent-ready, ADR-0013)

```
<area>: <summary, imperative, max 60 chars>

Intent: <why, one line>
Task: T-007
Changed: <component/file: what>; <...>
Capabilities: none | <capability semantics changed>
Spec: unchanged | ADR-00NN proposed
Verified: cargo test (<N> passed), clippy clean
Agents:
- <model name and version> (<provider>) | <role> | <task id>
- <one line for every other LLM that took part>
```

Every commit names every LLM that took part (owner, 4 Dec 2026): exact model name and version, the role it had (wrote the task, implemented, reviewed, judged, subject of the experiment) and the task id it was assigned. Example for a run task:

```
Agents:
- DeepSeek v4.1 flash high (opencode-go) | implemented and ran | T-107
- Claude Sonnet 5.5 (Anthropic) | wrote the task | T-107
- DeepSeek v4.1 flash (opencode-go) | subject of the experiment | T-107
```

Never guess a model: write the one you are running as. The loop runs as `DeepSeek v4.1 flash high (opencode-go)`; the model under test in EXP-002 runs is `DeepSeek v4.1 flash (opencode-go)` unless the task names another; the orchestrator who writes the tasks is `Claude Opus 5.5 (Anthropic)` unless the task says otherwise. List a reviewer only if the review happened before the commit.

`<area>` is one of: lexer, parser, ast, printer, check, interp, cgen, tlon, cli, diag, explain, spec, adr, tests, bench, corpus, loop.

## Hard limits

- Never run `git push`, never change git remotes, never rewrite history (`reset --hard`, `rebase`, `commit --amend` on existing commits).
- Never access the network except through `cargo` for allowed crates and the model calls of an experiment run (see Experiments).
- Never read or write outside this repository.
- Never touch `loop/`, `opencode.json` or `AGENTS.md` unless a task explicitly says so.
- If you create a file called `STOP` or find one, do nothing and end the session.
