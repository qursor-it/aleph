# E9 Racket control report (T-146)

Offline, standard-library-only report over the six E9 Haiku 5.5 logs
(`experiments/results/EXP-005-e9-haiku55-racket-{nocard,card}-r{1,2,3}.jsonl`)
and the C1 Haiku 5.5 Aleph and Python baselines
(`EXP-005-haiku55-{aleph,python}-r{1,2,3}.jsonl`).

## Commands

```sh
# Markdown report on stdout
python3 experiments/tools/e9/report.py

# JSON report and the markdown saved under .agent-tmp (gitignored)
python3 experiments/tools/e9/report.py --json > .agent-tmp/t146-e9-report.json
python3 experiments/tools/e9/report.py > .agent-tmp/t146-e9-report.md

# Offline tests, synthetic logs only
cd experiments/tools/e9 && python3 -m unittest -v test_report
```

Conventions follow the T-120/T-122 Claude reports: net input = input +
cache_read + cache_write - overhead per call; tokens/solved = (net input +
output + reasoning) / final passes; list USD/solved = sum of the rounds'
`usage.cost` (Claude Code list price) / final passes. The paired bootstrap
resamples the 156 problems with replacement keeping a problem's three reps
together (10,000 resamples, seed 0).

The card criterion is evaluated as written in
`experiments/explore/E9-racket-card.md`: "the card carries the value" if
Racket+card final is within 3 points of Aleph and its list USD per solved
ratio 95% CI upper bound is <= 1.10x Aleph; "the language carries the value"
if that interval's lower bound is > 1.0 (Aleph cheaper).
