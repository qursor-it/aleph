# EXP-002 A/B harness (T-037)

Runs **one condition on one task** for [EXP-002](../../EXP-002-ab-python.md):
generate a program, check it, run the task's hidden tests, feed back the result,
retry up to `--rounds`. Python 3 standard library only and offline by default.

The harness never calls a real model in its tests. The only network backend is
`openai:`; its response parsing is tested offline with a fixture response.

## Usage

Run from anywhere (paths are explicit):

```sh
python3 experiments/tools/harness/harness.py run \
  --task experiments/tasks/EXP-002-samples/algorithm-primes \
  --condition python \
  --model fake:answers.json \
  --cap-eur 0.50 \
  --prices prices.json \
  --out run.jsonl \
  --rounds 5 \
  --seed 7

python3 experiments/tools/harness/harness.py summary run.jsonl
```

`--condition` is one of `python`, `bash`, `aleph-llms`,
`aleph-llms-examples`. `--cap-eur`, `--prices` and `--out` are required.

Options:

- `--rounds N`: maximum generation rounds (default 5).
- `--seed N`: passed to the backend (and to OpenAI-compatible APIs).
- `--examples DIR`: task suite used for the five solved examples of
  `aleph-llms-examples`; required for that condition.
- `--llms PATH`: language reference for the Aleph conditions (default
  `<repo>/llms.txt`).
- `--prompt-extra-dir DIR`: append `DIR/<task>.md` to the user prompt after the
  task text (E8 pseudocode pilot, T-143); a missing file stops the run before
  its first model call, and the file's SHA-256 is recorded as
  `prompt_extra_sha256` in the provenance of every record (`null` without the
  option).
- `--max-tokens N`: `max_tokens` for the model call and for the cap estimate
  (default 4096).
- `--only task1,task2,...` (`run-suite` only): run just these suite tasks;
  unknown names stop the run before its first model call.
- `ALEPH`: Aleph binary for `aleph check --json` and hidden tests. Default
  `<repo>/target/release/aleph`. A relative value is resolved against the
  caller's cwd; for aleph conditions it must be an executable file, else the
  run stops before its first model call (T-133). The debug interpreter is ~4x
  slower and cannot meet the suite timeouts, so a binary under
  `target/debug/` is refused before the first model call: score with the
  release compiler (`cargo build --release`) (T-141).

### Backends

- `fake:<answers.json>`: replays a JSON list. Each entry is an answer string,
  or `{"text": "...", "usage": {"input": N, "cached_input": N, "output": N,
  "reasoning": N}}`. Used by the offline tests.
- `openai:<model>`: OpenAI-compatible `POST /chat/completions` via `urllib`.
  Base URL from `OPENAI_BASE_URL`, key from `OPENAI_API_KEY`; the key is never
  logged or written to the log. `completion_tokens` includes reasoning, so
  `output` is `completion_tokens - completion_tokens_details.reasoning_tokens`
  (never below 0) and `reasoning` is the detail count.

### Prices

`--prices` is:

```json
{"MODEL": {"input": 1.0, "cached_input": 0.5, "output": 2.0}}
```

Values are euro per million tokens. Lookup tries the full `--model` string,
then the `NAME` after `BACKEND:`, then `"default"`. New input is
`input - cached_input`, and reasoning tokens are charged at the output price.
Costs are kept as floats; the log keeps full precision.

## Spending cap

`--cap-eur` is mandatory: without it the command exits 2 with a clear message.
The cap is shared by every record already in `--out` (the sum of their
`cost_eur`), so several invocations can continue the same budget.

Before **every** model call the harness computes the worst-case cost:

```
prompt_chars / 4 * input_price + max_tokens * output_price   (per million)
```

If `previous_spend + worst_case > cap`, no call is made. The log receives an
event `{"event": "stopped", "reason": "cap", "message": "stopped: cap", ...}`
and the run closes with a summary line saying `passed: false`.

## Concurrent runs

`run` and `run-suite` take an exclusive `fcntl.flock` on `<out>.lock` and hold it
until the command returns. A second runner on the same `--out` exits 1 with
`another runner holds <out>.lock; refusing to write <out>` before any model
call, so two invocations cannot interleave records in one log (T-127).

## Prompts

The published templates are in [`prompts/`](prompts/), one system and one user
file per condition (`<condition>.system.txt`, `<condition>.user.txt`).
Placeholders: `{statement}`, `{read_files}`, `{write_files}`, `{llms}` and
`{examples}`. Aleph conditions embed the full `llms.txt`; the examples
condition also embeds up to five solved task folders from `--examples`
(`task.json` statement plus `ref/solution.aph`), always excluding the task being
run.

The model must answer with one fenced code block; the harness extracts the
**last** fenced block (falling back to the whole answer with an opening fence
line and a trailing unmatched fence removed if there is none, T-137).

## Round loop and feedback

Each round: build the prompt, call the model, static-check the extracted
program, run the hidden tests with `suite.run_tests`, then stop if every test
passed. Otherwise the next round includes feedback with the same shape for
every language:

1. `Static check: ok|failed`.
2. The checker output, truncated to 2000 characters. Checkers:
   - Aleph: `ALEPH check --json FILE`;
   - Python: `python3 -m py_compile FILE`;
   - bash: `bash -n FILE`.
3. The failing hidden tests, one block each: test name, expected stdout, and
   the actual result (stdout, exit code or other `suite` detail), each
   truncated to 500 characters.

Test results are given as feedback exactly as the protocol says, identically
for every language.

## Log schema

One JSON object per line. A round record:

```json
{
  "event": "round",
  "run_id": "0f3c...",
  "task": "algorithm-primes",
  "condition": "python",
  "model": "fake:/tmp/answers.json",
  "seed": 7,
  "round": 1,
  "prompt_chars": 1234,
  "usage": {"new_input": 900, "cached_input": 100, "output": 50, "reasoning": 10},
  "cost_eur": 0.00107,
  "wall_s": 0.42,
  "check_ok": true,
  "tests_passed": 4,
  "tests_total": 4,
  "passed": true,
  "program": "...the extracted program..."
}
```

Then a final line per run:

```json
{
  "event": "summary",
  "run_id": "0f3c...",
  "task": "algorithm-primes",
  "condition": "python",
  "model": "fake:/tmp/answers.json",
  "seed": 7,
  "passed": true,
  "rounds_to_pass": 1,
  "rounds": 1,
  "max_rounds": 5,
  "total_tokens": {"new_input": 900, "cached_input": 100, "output": 50, "reasoning": 10},
  "total_cost_eur": 0.00107
}
```

Cap-stopped runs add the `stopped` record before their summary.

Every `round`, `summary` and `stopped` record also carries provenance computed once per run: `commit` (full `git rev-parse HEAD` of the repo, or `null` if git fails), `dirty` (`true`/`false` from `git status --porcelain --untracked-files=no` excluding `experiments/results`, whose logs a run writes, or `null` if git fails), `llms_sha256` (SHA-256 of the language card used by the Aleph conditions, `null` for other conditions or a missing file) and `aleph_sha256` (SHA-256 of the Aleph binary used by the Aleph conditions, `null`
otherwise or if missing), plus `aleph_profile` (`debug` or `release` for Cargo's
`target/{debug,release}/` layout, `unknown` for another path, `null` for
non-Aleph conditions) (T-141) and `prompt_extra_sha256` (SHA-256 of the
`--prompt-extra-dir` file used for the task, `null` without the option; T-143).
Existing record keys and their order are unchanged; the five fields sit after
`seed` and `prompt_extra_sha256` after `aleph_profile`.

`summary LOG.jsonl` prints JSON grouped by condition with `runs`, `solved`,
`pass_at_1`, `pass_at_k` (any round), `k`, `mean_rounds_to_pass`,
`tokens_per_solved` (by kind), `cost_eur_per_solved`, `total_tokens` and
`total_cost_eur`.

## Tests

Offline; the fake model is the only backend used. The Aleph case is skipped
when no binary is present.

```sh
cd experiments/tools/harness && \
  ALEPH=/home/claude_mobile/projects/aleph/target/release/aleph \
  python3 -m unittest -v test_harness
```

## HumanEval A/B (`humaneval_ab.py`, T-086)

First phase of EXP-002 on the 156 HumanEval problems that exist in both languages (see `experiments/benchmarks/humaneval/`). One session per problem: the model gets the prompt (for Aleph, after `llms.txt`), answers with code, gets the **visible** check output (Aleph: `aleph check`; Python: the docstring examples run as checks) and retries, up to `--rounds` (default 5), stopping at the first visible pass. Hidden tests score every round but are never shown to the model.

```sh
python3 experiments/tools/harness/humaneval_ab.py calibrate --model opencode:opencode-go/deepseek-v4.1-flash
python3 experiments/tools/harness/humaneval_ab.py run --model opencode:opencode-go/deepseek-v4.1-flash \
  --lang aleph --rep 1 --out LOG.jsonl          # resumable: skips (problem, lang, rep) already logged
python3 experiments/tools/harness/humaneval_ab.py summary LOG.jsonl
```

The `opencode:` backend runs `opencode run --pure` with a tool-less `plain` agent in `.agent-tmp/exp002-oc`; its fixed system prompt is subtracted per call in the summary. `claude:MODEL` runs the Claude Code CLI (`claude -p --output-format json`, executable overridable with `CLAUDE_BIN`) on a subscription plan: each turn is one JSON object and the previous `session_id` is resumed with `--resume`; `cost` is the list price reported by the CLI, and thinking tokens are split out of `output_tokens` into `reasoning`. `run` calibrates the overhead once (the token count of a minimal call) and stores it in every record, so `summary`/`metrics` subtract that log's own overhead; `--overhead N` overrides it on either command. A backend failure stops the run without logging the problem. `ALEPH` (default `<repo>/target/debug/aleph`) may be relative to the caller's cwd: it is resolved to an absolute path before it is used from temp working directories, and an `aleph`/`surface` run stops with a clear error before its first model call if it is not an executable file (T-136). Tests: `cd experiments/tools/harness && python3 -m unittest test_humaneval_ab` (offline, fake model).

### Racket backend (E9, T-145)

`--lang racket` runs the same loop on the 156 problems of the Aleph set using
MultiPL-E's `humaneval-rkt.jsonl` prompts and rackunit tests
(`experiments/benchmarks/humaneval/racket/humaneval-rkt.jsonl`). The prompt is
MultiPL-E's `prompt` (a `#lang racket` header, comments and `;; >>>` examples,
ending in an unfinished `(define ...`); the model returns the complete
`#lang racket` program in one ```racket block. The card sent by default is
`experiments/explore/E9-racket-card.txt` (within 10% of `llms.txt` in
`aleph tokens`); `--no-card` omits it and records `llms_sha256: null` and
`"no_card": true` (card runs record the card's `llms_sha256`). `RACKET` (default
`~/opt/racket/bin/racket`) is resolved to an absolute executable path and a
racket run stops before its first model call if it is not executable. The
visible check compiles the program and runs the prompt's `;; >>>` examples as
rackunit `check-equal?` checks; hidden scoring appends the MultiPL-E tests and
runs `racket` with the same 10 s per-test timeout as Python. Rackunit prints
`FAILURE`/`ERROR` blocks and still exits 0, so failures are detected in the
output; syntax/expand/unbound errors are `no-compile` and check failures or
runtime errors are `wrong`. Tests cover 3 fixture problems (HumanEval 0, 1, 2)
with known-good and known-bad programs, plus syntax, card size/structure and
`--no-card` provenance.

## Whole suite (EXP-005 C3)

`run-suite` runs every task of a suite folder for `--reps` repetitions (the rep is stored as `seed`) and skips the (task, rep) pairs that already have a summary record in `--out`, so an interrupted run is resumed by running the same command again. Backend `opencode:<provider/model>` uses `opencode run` exactly as `humaneval_ab.py` does (tool-less agent, `--thinking`, retries, empty-answer retry); only the newest user message is sent each round, since opencode keeps the session. OpenCode Go is flat-fee: use `prices-flat.json` (all prices 0) with any `--cap-eur`.

```sh
python3 experiments/tools/harness/harness.py run-suite --suite experiments/tasks/EXP-005-hard \
  --condition aleph-llms --model opencode:opencode-go/deepseek-v4.1-flash \
  --cap-eur 1 --prices experiments/tools/harness/prices-flat.json --reps 3 \
  --out experiments/results/EXP-005-hard-aleph.jsonl
python3 experiments/tools/harness/harness.py summary experiments/results/EXP-005-hard-aleph.jsonl
```

Unlike `humaneval_ab.py`, this loop feeds back the failing tests themselves (EXP-002 protocol, "Round loop and feedback"): pass@1 is unaffected, final pass is "with test feedback".
