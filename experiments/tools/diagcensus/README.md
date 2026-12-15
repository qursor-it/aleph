# Diagnostic census

Reruns `aleph check --json` on every `round` record of harness logs whose
`check_ok` is false (offline, Python 3 standard library only). For each failed
round it records the first diagnostic code, its message and the source text at
its line/col (first 6 characters), plus the full set of diagnostic codes of the
round. Outputs JSON with every round and a markdown summary in deterministic
order.

```sh
# Markdown summary (top 20 first-diagnostic rows) or full JSON.
python3 experiments/tools/diagcensus/diagcensus.py experiments/results/LOG.jsonl
python3 experiments/tools/diagcensus/diagcensus.py LOG... --json --out report.json

# Which compiler to run (default: $ALEPH or target/debug/aleph).
python3 experiments/tools/diagcensus/diagcensus.py LOG --aleph $PWD/target/debug/aleph

# Tests (offline, fake checker, no compiler needed).
cd experiments/tools/diagcensus && python3 -m unittest -v test_diagcensus
```

Log records are JSON lines with `event: "round"`, `check_ok` and `program`;
records without `event: "round"` are ignored. A relative `--aleph`/`ALEPH` is
resolved to an absolute executable path before checking from a temp directory.
If a recorded program checks clean with the current compiler, its row code is
`OK`; a checker crash without diagnostics is `CRASH`. `--out` writes the chosen
format (markdown by default, JSON with `--json`) and prints nothing.
