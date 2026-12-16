# ADR-0055: Optional parentheses around an argument expression

Status: Proposed (prototype approved by the owner for measurement only, 4 Dec 2026). Owner, 16 Dec 2026: not accepted for now; E2 measured ~9% billed USD/solved, under the 25% bar. Revisit with syntax changes aimed at the errors T-121/T-138 found (`{`, `:`, missing `->`).
Date: 2026-12-04

## Context
T-100 classified the syntax passages in the recorded EXP-002 reasoning:
61.6% of the syntax characters are about counting the arguments of nested
prefix calls (`experiments/devprobe/syntax-cost.md`). The top candidate in
that report is optional parentheses: `( EXPR )` makes the extent of a nested
call explicit, the way every other language models it, without adding an
infix grammar or changing the AST.

The owner approved a prototype on 4 Dec 2026 to measure this option only.
This ADR is `Proposed`: the branch is never merged without the owner, and
`aleph fmt` still produces exactly one canonical text, so stored programs
and the existing goldens are unchanged.

Options (score 1-10):
- **Optional parentheses, not in the AST.** A group is pure syntax: the
  parser requires the expression inside to be complete (its arity filled),
  then returns the inner expression unchanged; the printer therefore never
  emits parentheses. Targets the dominant syntax cost with no checker,
  interpreter or C-backend change. **8**
- **Require parentheses around every nested call.** Changes every program
  and every golden, and costs the parentheses in all text. **2**
- **Do nothing.** 61.6% of syntax reasoning stays on arity counting. **4**

## Decision
- Lexer: `(` and `)` are punctuation tokens (like `[` and `]`), outside
  strings only.
- Parser: `( EXPR )` is a valid expression wherever an expression is
  allowed. The inner expression must be complete: if a call runs into `)`
  before all its arguments, the error is P002 with the call's arity and the
  arguments found. A missing `)` is P001 `expected )`. Parentheses do not
  create an AST node; the inner expression is returned with its own span,
  node ids and types.
- Printer: parentheses have no representation, so `aleph fmt` drops them and
  the canonical form of a whole program is unchanged. The round-trip
  invariant is still `print(parse(t)) == t` for canonical `t`.
- Checker, interpreter, C backend, `aleph explain` and the runtime are
  unchanged.
- `spec/grammar.ebnf` and SPEC §5 carry the rule marked `Proposed,
  ADR-0055`. `llms.txt` is unchanged; the measurement variant is
  `experiments/devprobe/llms-parens.txt` (T-103).

## Consequences
- Programs written with grouping parentheses compile and mean the same as
  their unparenthesised form; existing programs, goldens and the token
  budget are unaffected.
- The canonical text still has no parentheses, so `aleph fmt` removes them.
- The measurement (T-104) compares reasoning cost against the same-window
  baseline (T-101); adoption is a separate owner decision.
