# E8 pseudocode check and pilot/stage-2 preparation (T-143, T-147)

Offline check script for the E8 card (`experiments/explore/E8-pseudocode-pilot.md`):
the pseudocode files for all 50 EXP-005-hard tasks `experiments/explore/E8-pseudocode/<task>.md` (the 14 pilot files stay) must have
numbered steps, at most 60 lines, no Python keywords used as code (`def `,
`import `, `lambda`) and no line ending with a colon.

## Commands

```sh
# Check all 50 repository pseudocode files
python3 experiments/tools/e8/check_pseudocode.py
python3 experiments/tools/e8/check_pseudocode.py DIR  # another directory

# Offline tests
cd experiments/tools/e8 && python3 -m unittest -v test_check_pseudocode
```

The harness has `--prompt-extra-dir DIR` on `run` and `run-suite`: for every
task it appends `DIR/<task>.md` to the user prompt after the task text, and
records `prompt_extra_sha256` in the provenance of every round/summary/stopped
record. A missing file stops the run before the first model call. `run-suite`
also accepts `--only task1,task2,...` to select suite tasks (used by the E8
pilot to run only its 14 tasks from `experiments/tasks/EXP-005-hard`).

E8 pilot command (T-144, not run in T-143):

```sh
ALEPH=$PWD/target/release/aleph python3 experiments/tools/harness/harness.py run-suite \
  --suite experiments/tasks/EXP-005-hard \
  --only a-algo-islands,a-algo-shortest-route,a-algo-vending,a-files-inventory-backorders,a-files-room-bookings,a-text-expr-eval,a-text-markdown-toc,b-data-payroll-fixed,b-data-pivot-table,b-data-quoted-csv-select,b-json-patch-apply,b-json-path-query,b-json-sessionize,b-json-typed-csv \
  --condition aleph-llms --model opencode:opencode-go/deepseek-v4.1-flash \
  --cap-eur 1 --prices experiments/tools/harness/prices-flat.json --reps 3 \
  --prompt-extra-dir experiments/explore/E8-pseudocode \
  --out experiments/results/EXP-005-hard-e8-pseudo-aleph.jsonl
```
