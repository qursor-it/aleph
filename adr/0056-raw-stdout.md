# ADR-0056: Builtin `out` (raw stdout without newline)

Status: Proposed (written 2026-12-15 for T-140; no spec or compiler change until accepted)
Date: 2026-12-15

## Context
`print s` and `eprint s` always append LF, and no other builtin writes to
stdout: `write` writes a file (needs `fs.write`), and `write` to
`/dev/stdout` or `/proc/self/fd/1` traps R003. A program therefore cannot
produce stdout that does not end with LF, nor write a prefix and continue
exact output.

T-139 found this with `a-text-template-render` in EXP-005-hard: the task
copies a template to stdout character by character and says that everything,
"including the template's line endings and whether it ends with LF, is
reproduced exactly". Its hidden test `escape-and-braces` expects a non-empty
stdout without a final LF, and the Python reference ends with
`sys.stdout.write("".join(out))`. Every `print` call would add a byte the
expected output does not have; not printing loses the text. The task is
unsolvable in Aleph without a raw stdout mechanism (14/15 of the hard-suite
census solvable, 1/15 not, `inbox/2026-12-15T19-24-T-139.md`).

## Options (score 1-10)
- **Builtin `out s : str -> unit`, writes `s` with no newline.** Effectful,
  capability none (stdout is always allowed, ADR-0008). One short name, the
  same shape as `print`/`eprint`; no existing program or golden changes.
  **8**
- **Make `print` not append LF and add `println`.** Breaks every existing
  program, golden, inline example and `llms.txt` example, and reverses the
  meaning of the name models already use. **2**
- **Allow `write "/dev/stdout"` or a stdout path special case.** Makes exact
  output depend on filesystem paths and POSIX devices, gives stdout an
  `fs.write` dependency (or an exception to ADR-0008), and keeps a
  three-line workaround where a builtin belongs. **2**
- **Do nothing.** Tasks whose expected stdout does not end with LF stay
  unsolvable in Aleph and must be excluded from Aleph suites; the cost of
  the builtin is one line in the spec and `llms.txt`. **3**

## Decision
- `out s : str -> unit`.
- `out` is **effectful** (`Effect::Effectful`), like `print`/`eprint`: a
  function that calls `out` is effectful and exempt from E001 (ADR-0022),
  `@out` is T006 like any effectful builtin, and an example calling `out`
  runs hermetically with its output sent to the discarded stdout sink
  (ADR-0022).
- Capability **none** (stdout is always allowed, ADR-0008); no trap.
- It writes exactly the UTF-8 bytes of `s` to stdout and nothing else:
  `out ""` writes no bytes, `out "a"` writes `a` (0x61), not `a\n`.
- Ordering and buffering match `print`: bytes are written to stdout in call
  order, `out` does not flush by itself, stdout is flushed at normal exit
  and before trap/error output (`interp::run_main`, `aleph_trap_at` in
  `tlon/tlon.c`), and `eprint` still flushes stdout before writing stderr.
  Both engines are byte-identical.
- `out` becomes a reserved builtin name (T005): parameters, `let` bindings,
  lambda/match binders, function names and constructors may not be named
  `out`. It is added to `spec/lexicon.toml` `[builtins].names` and
  `lexicon::BUILTINS` (the lexicon mirror test and `builtins::BUILTINS`
  equality test enforce agreement).
- `llms.txt`: add `out str->unit !` to the builtin table and make the
  semantics phrase say `print`/`eprint` add LF and `out` does not;
  regenerate with `aleph llms`, update the `spec/SPEC.md` digest in
  `compiler/src/llms.rs`, and keep the `tests/llms.rs` 2110-token budget
  (ADR-0026; if the measured estimate exceeds it, amend ADR-0026 as for
  ADR-0036 instead of hiding the line).
- `spec/SPEC.md` §5.1: effectful table row
  `out s | str -> unit | none (stdout always allowed)`.

## Implementation checklist (only after owner acceptance)
1. `compiler/src/builtins.rs`: `BuiltinSpec` for `out` in sorted position
   (after `ord`, before `print`), arity table entry `("out", 1)`, and the
   effectful-without-capability test now expects `["eprint", "out", "print"]`.
2. `compiler/src/lexicon.rs` and `spec/lexicon.toml`: builtin name `out`.
3. `compiler/src/interp.rs`: `"out"` arm writes `as_str(&args[0])` bytes with
   no `\n`.
4. `compiler/src/cgen.rs`: calls dispatch through `aleph_b_{name}`, so no
   special case is expected beyond the runtime function; confirm with the
   differential golden.
5. `tlon/tlon.h` and `tlon/tlon.c`: `AlValue aleph_b_out(AlValue text)`
   writes the bytes to stdout without a newline and returns `aleph_unit()`;
   add a `tlon/test_tlon.c` case for `out`/`print` ordering and no trailing
   LF.
6. Tests first: `tests/aph/run_out.aph` + `.out` golden with `out` followed
   by `print` (and `eprint` with `.merged` if needed) and a non-empty output
   with no final LF; the differential suite compares interpreter and native.
   Effectfulness/E001 and hermetic `ex` behaviour follow from the builtin
   table; add a unit test if any path is special-cased.
7. Solvability follow-up: rename local bindings named `out` in the existing
   `experiments/solvability/EXP-005-hard/` programs that pass them
   (`a-algo-shortest-route.aph`, `a-text-markdown-toc.aph`,
   `b-data-pivot-table.aph`, `b-json-typed-csv.aph`, `a-algo-vending.aph`),
   then write the `a-text-template-render.aph` program and run its hidden
   tests via `suite.py` (completes the T-139 census to 15/15).

## Consequences
- Programs can write exact stdout bytes, with or without a final LF;
  existing `print`/`eprint` programs, goldens and examples are unchanged.
- One new reserved builtin name and one line in `llms.txt`; no new
  capability, diagnostic code or trap; interpreter and C backend stay
  identical.
- If the owner rejects this ADR, the language stays without raw stdout and
  tasks such as `a-text-template-render` stay unsolvable in Aleph.
