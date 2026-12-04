# TASKS

Format: `- [ ] T-NNN title — refs` . Mark done with `- [x]`. Blocked: append `BLOCKED: reason`.
Work top to bottom. Add new tasks with the next free id where they belong.

## M1 — Core (lexer → parser → printer → checker → interpreter)

- [x] T-001 Cargo crate `compiler/` (alephc, bin `aleph`), CLI skeleton with subcommands from SPEC §11 returning "not implemented" diagnostics; CI script `scripts/check.sh` running fmt, clippy, test — SPEC §11, ADR-0002
- [x] T-002 Diagnostics module: struct + JSON output per SPEC §9; `spec/diagnostics.md` table — ADR-0011
- [x] T-003 Lexicon module mirroring `spec/lexicon.toml` + test that they match — ADR-0005
- [x] T-004 Lexer: line structure, token classes, L001/L002, golden tests — SPEC §1–2
- [x] T-005 AST types with node ids (pre-order), `aleph ast` JSON output — ADR-0003 (`aleph ast` wired in T-007)
- [x] T-006 Parser pass 1: collect use/type/fn headers and signatures (types parsed prefix) — SPEC §3–4
- [x] T-007 Parser pass 2: arity-directed expressions, body lines (doc/ex/let/do/result), P001–P003 — SPEC §5, ADR-0004
- [x] T-008 Printer: canonical form; round-trip property tests; `aleph fmt` — SPEC §10
- [x] T-009 Canonical check F001 with `canonical` field in diagnostic — SPEC §10
- [x] T-010 Type checker: primitives, lists, opt/res, records, bidirectional ok/err/none, T001/T005/T010 — SPEC §4–5
- [x] T-011 Builtin table (types, arity, effect, capability) shared by parser, checker, interpreter — SPEC §5.1
- [x] T-012 Capability checker C001/C002/C003 — SPEC §8, ADR-0008, ADR-0020
- [x] T-013 Interpreter: all expressions and builtins, traps R001–R004 with JSON + exit 70 — SPEC §6, ADR-0009
- [x] T-014 Examples runner: E001/E002, `aleph test`, run inside `aleph check` — ADR-0010, ADR-0022
- [x] T-015 Golden test harness: one `compiler/tests/golden.rs` for `.out`/`.diag`/`.ast`/`.fmt`, orphans rejected, hermetic run dirs; SPEC §12 examples + 15 benchmark programs
- [x] T-016 `aleph explain` (deterministic): capabilities, signatures, docs, examples, call graph; text and `--json`

## M2 — Native (C backend + Tlön runtime)

- [x] T-017 Tlön runtime in C: arena allocator, strings, lists, checked arithmetic, traps, capability checks — ADR-0006, ADR-0007
- [x] T-018 C codegen for expressions and functions; `aleph build` invokes `cc` — ADR-0006
- [x] T-019 C codegen for all builtins incl. map/filter/fold via function pointers
- [x] T-020 Differential tests: interpreter vs native output identical for all golden programs
- [x] T-021 Benchmark harness `bench/run.sh`: time + memory of native Aleph vs Python vs C on `bench/tasks.md` programs (write reference versions)
- [x] T-032 Fix f64 `sort`: every NaN after `inf` whatever its sign bit (x86-64 vs arm64 differed) — ADR-0024
- [x] T-033 Fast path codegen: unboxed i64/f64/bool, no per-node depth accounting, exact R004 via slow fallback — ADR-0027

## M3 — Agent tooling

- [x] T-022 `llms.txt` at repo root: compact spec (target < 2000 tokens) + 10 canonical examples, generated from SPEC
- [x] T-023 `fix` suggestions in diagnostics for the 10 most common errors (arity, missing try, missing capability, non-canonical) — arity (P002) deliberately gets no fix, see ADR-0028
- [x] T-024 Node-level edit command `aleph edit FILE --json EDITS` (replace/insert/delete by node id) — ADR-0003
- [x] T-025 MCP server (stdio) exposing spec, check, run, test, fmt, explain, edit — design doc §5.5. Write a Proposed ADR for crate choice first.
- [x] T-026 Token counter `aleph tokens` with pluggable tokenizers (start with a local BPE file if provided; otherwise stub + ADR)

## v0.2 language (do not start before M2 is done)

- [x] T-027 `dict K V` type and builtins (Proposed ADR first)
- [x] T-028 JSON parse/print (Proposed ADR first)
- [x] T-029 Sum types + `match` (Proposed ADR first)
- [x] T-045 Lambdas, syntax: keyword `lam` in lexer/lexicon, parser (binder count from the higher-order builtin's function parameter), AST node with ids, printer canonical form, round-trip tests; P-error outside a function-argument position — ADR-0037
- [x] T-046 Lambdas, checker: check non-function arguments first, bind lambda binders from the instantiated signature, body type rules for map/filter/fold/map2, T005 for binders, captures of params/lets/match binders/outer binders — ADR-0037
- [x] T-047 Lambdas, interpreter: function values with captured values; goldens for map/filter/fold/map2 with captures, nested lambdas, traps inside lambdas (R001/R002/R004) — ADR-0037
- [x] T-048 Lambdas, native: `AlFn` with a captured-values array, lifted static C functions, callback signature passes the `AlFn`; update wrappers and `tlon/test_tlon.c`; differential tests byte-identical incl. traps — ADR-0037
- [x] T-049 Lambdas, tooling: `aleph explain` text and JSON, `aleph edit` on lambda nodes, MCP, `llms.txt` (budget amendment in ADR-0026 if needed) — ADR-0037
- [x] T-050 Recount the HumanEval part of the token corpus with lambdas on compiled, test-passing Aleph code and compare with the ADR-0037 estimate (median 0.81 Aleph/Python); report in experiments/ — ADR-0037
- [x] T-051 Generated C clean under `-Wall -Wextra`: unused `L_epilogue` labels in slow bodies, unused `L_n` location constants, set-but-unused temporaries in `main`; then build goldens with those flags in the differential test
- [x] T-052 Interpreter: compute each lambda's capture names once (when the `lams` table is built) and avoid cloning the captured env per call; keep traps and depth identical
- [x] T-044 Builtins `ord` (str -> opt i64, code of the first Unicode scalar; `none` on empty) and `chr` (i64 -> opt str, `none` outside valid scalars), in interpreter, Tlön and llms.txt, with goldens and differential tests. Found by the 18 Nov pilot: without them a model rebuilt character codes from an alphabet string and failed (HumanEval 66). Proposed ADR first (ADR-0035)
- [x] T-030 Scoped regions in Tlön — ADR-0007, ADR-0039 (resumed by the project owner on 20 Nov 2026: "complete the open tasks in order")
- [x] T-031 `net.host` + `fetch`, `time`, `env` capabilities — ADR-0038 (resumed by the project owner on 19 Nov 2026 after reviewing the pilot)
- [x] T-053 Regions for lambda bodies: mark/reset in the lambda code as for user functions (safe: map/filter/fold/map2 store a result after the lambda returns), so `fold lam ...` in `main` reclaims temporaries — ADR-0039, found by the T-030 review
- [x] T-034 Generated C: user fn names share the `aleph_fn_*` prefix with Tlön (`fn kind` clashes with `aleph_fn_kind` in tlon.h, X004); use a distinct prefix or rename the runtime symbol

## Experiment-ready (freeze for experiments)

- [x] T-043 Checklist for the `v0.2-experiment` freeze in `experiments/FREEZE.md`: which v0.2 features are in (dict, JSON, sum types + match, T-030, T-031, T-034), what is out, and the commands that must pass. A person creates the tag; the agent only prepares the checklist.

## Experiment tools (only when the named protocol is `approved`; see AGENTS.md, Experiments)

- [x] T-035 Trace importer (two formats → one JSONL schema), span classifier, token counter and report — EXP-001
- [x] T-036 Task suite format, 5 sample tasks and validator (statement, inputs, hidden tests, declared files) — EXP-002
- [x] T-037 A/B harness: one condition × one task, round loop with per-language feedback, token and cost log, spending cap; offline tests with a fake model — EXP-002
- [x] T-038 File-access logging sandbox for Python and bash programs — EXP-002
- [x] T-039 BPE counter in `aleph tokens` reading a local vocabulary file given by path (follow-up to ADR-0031) — EXP-003
- [x] T-040 Corpus layout (one folder per program, one file per language, shared tests), verification script and report — EXP-003
- [x] T-041 Orbis generator: task statements → verified programs and repair triples, deduplicated against the EXP-002 suite — EXP-004
- [x] T-042 RL reward function wrapping `aleph check`, examples and hidden tests, with a time limit — EXP-004

## Autonomous (owner mandate of 20 Nov 2026)

Goal: make Aleph the cheapest language for agents to read and write correctly. Metrics: tokens vs Python on verified programs (`experiments/tools/corpus` report), problems solved by a model writing Aleph (EXP-002 harness, run by a person), compile errors per problem (replay of recorded model answers). Tasks below are chosen by the agent ("autonoma"); each decision is logged in PROGRESS.md.

- [x] T-054 (autonoma) Replay metric: `experiments/tools/replay/` re-checks every recorded model answer (pilot probe runs, harness logs) with the current compiler, raw and after `aleph fmt`, and reports check-clean rate and diagnostic codes per condition; baseline logged. Offline, never reads hidden tests
- [x] T-055 (autonoma) Formatting left to the toolchain: `check`/`run`/`test`/`build` accept any layout that parses (F001 becomes a warning with the canonical text; `--strict` keeps it an error for CI and the goldens); llms.txt drops the layout rules it no longer needs. Proposed ADR (refines ADR-0003; text stays canonical through `aleph fmt`)
- [x] T-056 (autonoma) `[]` as an empty list when the expected type is known (`empty T` stays valid and canonical printing keeps `empty T`); pilot answers failed with P001 "empty list". Proposed ADR
- [x] T-057 (autonoma) `sortby f xs` (key function, stable, keys i64/f64/str): ranking tasks needed zero-padded complemented string keys (EXP-002 sample text-top-words). Proposed ADR, both engines, llms.txt within budget
- [x] T-059 `build_deep_list` (compiler/tests/cli.rs, 3000-item list literal in a 5000-deep recursion): two `cargo test` runs hung 4h40 in `cc1 -O2` on 20 Nov while the VPS was overloaded; not reproduced afterwards (gcc 1.5-2.9 s). Give native builds in tests a timeout (kill cc, fail with a clear message), measure gcc time/memory on the generated C, and shrink the generated code if it is the cause
- [x] T-058 (autonoma) Inline rule-3 fast path in `aleph_region_exit` (root in the head chunk past the mark and region < 256 KiB: return without the call); T-053 review measured ~13% on hot `map lam`
- [x] T-060 (autonoma) `mapr f xs` (f: A -> res B E; result res (list B) E, first error wins, both engines): the 4 worst corpus programs (histogram 2.77, maxmin 2.56, total 2.21, csv 3.02 Aleph/Python chars4) all spell "parse every string, stop at the first error" as a fold over a `res` accumulator with two helper functions. Proposed ADR; `@int` must be usable as f if builtins are allowed as fn refs
- [x] T-061 (autonoma) `repeat s n -> str` and `index xs x -> opt i64`: histogram builds `"*" * n` with join/map/range and a helper; csv finds a column with a recursive helper. Proposed ADR, llms.txt within budget
- [x] T-062 (autonoma) Compact C for literal lists: a list literal whose items are i64/f64/bool literals becomes one static table plus one depth check at the first item (same R004 location), instead of a temporary and an eval_enter/leave per item. The build_deep_list program (3000 items) generates 916 KB of C; gcc -O2 needs 47 s and 646 MB (T-059 measurement), which under memory pressure stalled the VPS for hours. Done for i64 and bool; f64 lists keep the old path
- [x] T-063 (autonoma) Rewrite the Aleph versions of the EXP-003 corpus idiomatically with today's language (lambdas, `[]`, mapr/sortby/repeat/index, `join [..] ""` for string building), not golfed: several bench programs predate lambdas and carry one-line helpers (`matches`, `keep`, `nonempty`, `number`). Every version keeps passing `corpus.py verify`; ratios before/after logged
- [x] T-064 (autonoma) `sqrt x -> f64` builtin (f64 -> f64, NaN for negative input as IEEE): the points program carries a 40-step Newton loop because Aleph has no square root. Proposed ADR, both engines identical (C `sqrt` is correctly rounded, Rust `f64::sqrt` too), llms.txt within budget

- [x] T-065 (autonoma) Guard lines: a non-last body line `if C E` (two arguments) returns `E` when `C` holds, else the body goes on. The replay's most common remaining error (7 of 12 diagnostics, P002 on Python-style early returns in fewshot `unique` and lite `x_or_y`). Parser, checker, both engines, printer, explain, SPEC, grammar, llms.txt within budget, goldens — ADR-0044
- [x] T-066 (autonoma) `cat` on lists: `cat T,T->T` with T `str` or `list U` (dev probe run1: `rotate` wrote `cat` on lists, `merge` built a reversed list with `push`). Both engines, llms.txt within budget, goldens — ADR-0045
- [x] T-067 (autonoma) Builtin `tof i64->f64` (dev probe run1 wrote this helper through `float cat show n ".0"` twice and named it `tof`; 5 HumanEval headers mix i64/f64). Both engines, reserved name, llms.txt within budget — ADR-0046
- [x] T-068 (autonoma) llms.txt example of idiomatic loops: replace the `run_eprint` example (stderr ordering, which no probe task needed) with a golden showing `filter`/`map`/`fold` + `lam` over a list and over `range 0 len xs`, a guard, `mapr`, `cat` on lists; keep 10 examples and the budget. Measure with dev probe run3 on tasks2 (size and helper count vs run2)
- [x] T-069 (autonoma) llms.txt: `push` signature says "(at end)": three dev probe answers built lists reversed with `push REC x`. Measured with runs 4-5 (isolated workspace from run5 on)
- [x] T-070 (autonoma) Corpus refresh with ADR-0044/0045 (guards, `cat` on lists): points (dead `addf` helper and the recursive perimeter loop -> `map2` over the rotated list), maxmin (guard instead of the `emit` helper), gcd, files-copy-prefix, text-top-words; idiomatic, not golfed; corpus verify passes
- [x] T-071 (autonoma) Builtin `fields str->list str` (split on runs of ASCII whitespace, no empty items; Python `split()`, Go `strings.Fields`): text-top-words and the word-counting probe tasks spell it as a filter over `split s " "`. Both engines, reserved name, HumanEval translator reserved list updated, llms.txt within budget (shorten section 8) — ADR-0047
- [x] T-072 (autonoma) Builtin `okor x e` (`opt T`/`res T U`, E -> `res T E`; Rust `ok_or`/`map_err`): dev probe answers test-then-unwrap (`if has X ok else X d err e`), parse twice, and two hidden-test failures came from `try` passing the builtin's own error message. Both engines, reserved, llms.txt within budget, corpus json-field — ADR-0048
- [x] T-073 (autonoma) `E002` names a list found reversed (`push` built front-first): the commonest wrong answer in dev probe runs 1, 3, 5, 8; message only, no llms.txt cost; golden ex_e002_reversed — ADR-0049
- [x] T-074 (autonoma) llms.txt prose trim without content loss for writing code (§9 diagnostics shape, §10 canonical form, §4 "prefix, fixed arity", §11 `llms`, RFC 8259, `sort` ascending, §2 duplicates): 8433 -> 8212 chars; dev probe run9 (tasks4) 19/20 with the trimmed text
- [x] T-075 (autonoma) Corpus EXP-003 rewrites with okor/inline single-use helpers/`do try write`: data-csv-column-sum, text-top-words, gcd, json-field, files-copy-prefix; corpus verify passes
- [x] T-076 (autonoma) T001 on `len STR` / `count LIST` names the other builtin, no misleading `show` fix (dev probe run9 `wrap`) — ADR-0050
- [x] T-077 (autonoma) llms.txt `total` example uses `okor` and `fields`; a "prefer map/fold" line was measured (dev probe run10, run11) and dropped; new task set 5 (run12, run12-haiku)
- [x] T-078 (autonoma) prepend example `cat [0] [1 2]` in llms.txt against the `push` reversal: measured (run13, 0 uses, reversal still there) and dropped
- [x] T-079 (autonoma) `len` also takes a `str` (bytes, like `count`): the most frequent T001 across two models — ADR-0051
- [x] T-080 (autonoma) `match` on `opt`/`res` with arms `some x A none B` / `ok x A err e B`, written spontaneously by DeepSeek in run6 and run13 — ADR-0052
- [x] T-081 (autonoma) same model writes the 40 set 4/5 tasks in Python: model-written Aleph is 0.98x (Haiku) / 1.11x (DeepSeek) the size of its Python (logic, chars); experiments/devprobe/pyratio.py
- [x] T-082 (autonoma) builtin `nth xs i` (trap R006 out of range) instead of `else at xs i DUMMY` (320 uses in the probe answers) — ADR-0053
- [x] T-083 (autonoma) repetitions: 3 DeepSeek Aleph runs of set 5 and 2 more DeepSeek Python runs; model Aleph/Python 0.80-1.10 (mean ~0.93) on the current llms.txt
- [x] T-085 owner decisions for v0.2-experiment: ADR-0032..0053 Accepted, ADR-0054 out of the tag, llms.txt budget stays 2110; FREEZE commands re-run
- [x] T-086 (autonoma) EXP-002 HumanEval runner: humaneval_ab.py (opencode backend, visible-only feedback, hidden scoring, resumable), Python side of the 156 problems — EXP-002
- [x] T-087 (autonoma) EXP-002 first phase run: 156 HumanEval x Aleph/Python x 3 reps with DeepSeek; experiments/results/EXP-002.json — EXP-002

## December plan (owner, 3 Dec 2026) — work plan doc "Aleph — piano di lavoro dicembre 2026"

Goal: find and cut why Aleph costs ~8x Python's tokens per solved HumanEval problem (EXP-002 first phase: reasoning 3808 vs 121 tokens per session, spec ~3100). Baseline log: `experiments/results/EXP-002-humaneval.jsonl`. The 30-problem sample used below is `random.Random(2026).sample(sorted(names), 30)` over the 156 problem names; save it once in `experiments/devprobe/sample30.txt` and reuse it.

- [x] T-088 (autonoma) `humaneval_ab.py`: pass `--thinking` to `opencode run` and store each round's reasoning text in the round record (`reasoning_text`; the `reasoning` events' `part.text`, joined). Offline unit test on a fixture event stream. Acceptance: tests green; one real call (`run --only HumanEval_0_has_close_elements --lang aleph --out .agent-tmp/t088.jsonl`) logs a non-empty `reasoning_text`. — EXP-002
- [x] T-089 (autonoma) run: the 30 sampled problems x {aleph, python}, rep 1, model `opencode:opencode-go/deepseek-v4.1-flash`, with reasoning text, log `experiments/results/EXP-002-reasoning.jsonl`. Inbox report: first/final pass and median reasoning, input, output tokens per language, next to the same 30 problems in the baseline log (all 3 reps). — EXP-002 run
- [x] T-090 (autonoma) classify the Aleph reasoning of T-089: `experiments/devprobe/reasoncls.py` (stdlib, offline test on fixtures) tags each session with every category that applies — `python-draft` (a Python code block or `def`/`return` lines), `syntax` (prefix notation, arity, parsing, indentation talk), `spec-lookup` (looking for a builtin, its name or signature in the spec), `examples` (working out `ex` lines), `problem` (the task itself) — and the share of reasoning characters in each. Then read 10 sessions by hand and quote short excerpts. Report `experiments/devprobe/reasoning.md` + inbox report with the table and the main cause. — EXP-002
- [x] T-091 (autonoma) variant A, solved examples: `humaneval_ab.py --llms PATH` (default `llms.txt`; the record keeps the file's sha256). Write `experiments/devprobe/llms-examples.txt` = current `llms.txt` + 5 solved Aleph programs on problems NOT in HumanEval (string, list, dict, recursion, float), each verified with `aleph test`. Do not change `llms.txt`. Offline test for the option. — EXP-002
- [x] T-092 (autonoma) run variant A: the 30 sampled problems x aleph x 3 reps with `--llms experiments/devprobe/llms-examples.txt`, log `experiments/results/EXP-002-varA.jsonl`. Inbox report: first/final pass, rounds, tokens per solved computed from raw total input per session (input + cache read + cache write, as in T-089) plus output and reasoning, never with the fixed 7371 overhead against the baseline on the same 30 problems and reps. — EXP-002 run
- [x] T-093 (autonoma) per-run prompt overhead: `calibrate` returns the empty-call token count and `run` stores it in every record, so `summary`/`metrics` subtract the log's own overhead instead of a fixed number. T-089 measured Python first-call input 8230 vs 7543 in the EXP-002 baseline (+687 with the same `llms.txt`), so a fixed 7371 shifts net-input and tokens/solved between runs. — EXP-002
- [x] T-094 (autonoma) variant B, syntax-first spec (T-090: 54% of Aleph reasoning is syntax and builtin lookup, 6% the problem): write `experiments/devprobe/llms-syntax.txt` = current `llms.txt` reorganised so the model need not reconstruct the grammar: (1) a "How to read an expression" block first: prefix calls take exactly their arity, nested calls parse left to right, 3 worked parses of real lines shown as bracketed trees; (2) every builtin in one table `name arity signature`, grouped by type (list, str, dict, num, opt/res); (3) the rest of `llms.txt` unchanged. Every Aleph line in it passes `aleph check`. Report its size in chars and in `aleph tokens` next to `llms.txt`. Do not change `llms.txt`. Offline check only. — EXP-002
- [x] T-095 (autonoma) run variant B: the 30 sampled problems x aleph x 3 reps with `--llms experiments/devprobe/llms-syntax.txt`, log `experiments/results/EXP-002-varB.jsonl`, with reasoning text; then `reasoncls.py` on it. Inbox report: the T-092 table for B, plus the reasoning categories next to T-090. — EXP-002 run
- [x] T-096 (autonoma) diagnose variant B's first-round misses: replay the 17 failed sessions of `experiments/results/EXP-002-varB.jsonl` through `aleph check`/`aleph fmt`, group by diagnostic code, and compare with the baseline round-1 failures on the same 30 problems; bootstrap the pass@1 gap to separate syntax-text harm from sample noise. Offline, no hidden tests. — EXP-002
- [x] T-097 (autonoma) L002 on a raw newline inside a `doc`/string literal: name the cause (a string cannot span lines) and suggest the escaped `\n`; 4 of the 17 varB first-round failures are multi-line `doc` strings (`experiments/devprobe/varB-diagnosis.md`). Message/fix only, no semantics change; golden `.diag` — T-096
- [x] T-098 (autonoma) P002 on a 2-argument `if` as the last body line: the guard form (ADR-0044) needs a following line, the last body expression needs the 3-argument `if`; 7 of the 17 varB first-round failures are Python-style `if` uses (`experiments/devprobe/varB-diagnosis.md`). Message/fix only, no semantics change; golden `.diag` — ADR-0044, T-096
- [x] T-099 (autonoma) second model, same sample: list the models opencode-go offers (`opencode models opencode-go`), pick one that is not DeepSeek and exposes reasoning with `--thinking`; calibrate it, then run the 30 sampled problems x {aleph, python} x rep 1 with plain `llms.txt`, log `experiments/results/EXP-002-model2.jsonl`; then `reasoncls.py` on it. Inbox report: the T-089 table (first/final pass, median raw input, reasoning, output per language) and the reasoning categories next to T-090, so we learn whether the ~30x reasoning gap is DeepSeek-specific. If no second model exposes reasoning, report that and still run without it. — EXP-002 run
- [x] T-100 (autonoma) anatomy of syntax reasoning (input for option D, a language change the owner decides): from the `reasoning_text` of `EXP-002-reasoning.jsonl` and `EXP-002-varB.jsonl` (Aleph sessions), take the passages `reasoncls.py` tags `syntax` and count which construct each one is about: nested-call arity counting, `let`, `if`, `lam`, list literals, operators (`+ - < ==`), blocks/indentation, type annotations, other. Write `experiments/devprobe/syntax-cost.md`: ranked table (share of syntax chars per construct), 2 short quotes per top construct, and for the top 3 one candidate change each (e.g. optional parentheses, infix arithmetic) with the expected effect. Notes only: no ADR, no spec or compiler change. Offline, with a fixture test for the counter. — EXP-002
- [x] T-101 (autonoma) baseline re-run in the same window as variant P: the 30 sampled problems x aleph x 3 reps with plain `llms.txt` and the current compiler (it has the clearer L002/P002 messages), log `experiments/results/EXP-002-base2.jsonl`, `--thinking` on, calibrated overhead stored. Inbox report: the T-092 table next to the 28 Nov baseline on the same problems. — EXP-002 run
- [x] T-102 (autonoma) option D prototype, approved by the owner for measurement only (4 Dec): write `adr/0055-optional-parentheses.md` with status `Proposed` (ADR-0054 is taken on `agent/helper-lite`): `( expr )` may wrap any argument expression to make its extent explicit; the parser checks that the call inside is complete (its arity filled) and errors P002 otherwise; the canonical printer drops redundant parentheses, so `aleph fmt` output stays the one canonical form and stored programs are unchanged. Implement in lexer, parser, printer only (no checker/interp/cgen change: the AST is the same), grammar.ebnf and SPEC note marked `Proposed, ADR-0055`, golden tests (parenthesised nested calls, a wrong-arity call inside parentheses, an unbalanced parenthesis, fmt round-trip removing them). All existing tests stay green. This branch (`agent/loop-parens`) is never merged without the owner. — EXP-002
- [x] T-103 (autonoma) variant P spec: `experiments/devprobe/llms-parens.txt` = `llms.txt` + one short paragraph (at most 400 chars) after the expression rules: parentheses may group any argument to make nested calls easier to write, e.g. `print (show (sort [3 1 2]))`; `aleph fmt` removes them. Every example passes `aleph check` with the T-102 compiler. Report size next to `llms.txt`. — EXP-002
- [x] T-104 (autonoma) run variant P: the 30 sampled problems x aleph x 3 reps with `--llms experiments/devprobe/llms-parens.txt` and the T-102 compiler, log `experiments/results/EXP-002-varP.jsonl`, then `reasoncls.py` and `syntaxcost.py` on it. Inbox report: the T-092 table for P next to T-101 (same window, raw totals), how many sessions used parentheses, and the syntax construct table next to T-100. — EXP-002 run
- [x] T-105 (autonoma) variant P2, parentheses shown, not just allowed (T-104: only 2/90 sessions used the optional parentheses, so P measured nothing): write `experiments/devprobe/llms-parens2.txt` = `llms-parens.txt` with every Aleph example line in the spec rewritten so each nested call that is an argument is wrapped in parentheses (e.g. `print (show (sort [3 1 2]))`, `if (< n 2) n (+ (fib (- n 1)) (fib (- n 2)))`), and the parentheses paragraph saying this is the recommended way to write. Each rewritten example must pass `aleph check` (T-102 compiler) and `aleph fmt` must give back the original line. Then run the 30 sampled problems x aleph x 3 reps with it, log `experiments/results/EXP-002-varP2.jsonl`, and `reasoncls.py`/`syntaxcost.py` on it. Inbox report: the T-104 table for P2 next to base2 and P, adoption count, and the syntax construct table. If calibrate moved more than 100 tokens from 8076, say so. — EXP-002 run
- [ ] T-106 (autonoma) `humaneval_ab.py metrics` crashes with `ZeroDivisionError` on a log that has only one language (a one-sided run like T-101/T-104/T-105): report metrics only for the language(s) present and keep the gap/interval code only when both are there; offline unit test with a one-language fixture. Found by T-105. — EXP-002

