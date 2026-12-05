---
id: E3
title: The compiler as a tool while reasoning
status: proposed
branch: agent/explore-e3
---

**Hypothesis.** The model guesses in its head how a line will parse. If it can ask the compiler during the session (check a draft, see the parse as a bracketed tree), it reasons less and fails less on the first answer.

**Work.** A harness condition where the model has two tools: `check` (runs `aleph check --json` on a draft) and `parse` (prints the draft with every call bracketed). Tool calls and their tokens are logged separately. First verify that `opencode run` with a custom agent can expose these tools and report their usage; if it cannot, report that and close the path.

**Measure.** 30 x 3 against a same-window baseline; tokens include every tool call and result.

**Abandon if** total tokens per solved problem, tool traffic included, do not fall by at least 15%.

**Cost.** Moderate; no language change.

## Outcome

**Feasibility probe, 2026-12-05 (agent, T-114).** Answer: **yes, custom tools backed by `target/debug/aleph` work, and `--format json` reports each tool call and the token usage of the assistant step it happens in.** The path is not blocked; nothing needs a language change.

What was tried (1 model call, inside the 3-call limit):

- Config `.agent-tmp/e3probe/opencode.json` (ignored by git) runs the already-built MCP server as a local MCP server and defines an agent that only uses it:
  ```json
  {
    "model": "opencode-go/deepseek-v4.1-flash",
    "mcp": {"aleph": {"type": "local",
                      "command": ["<repo>/target/debug/aleph", "mcp"], "enabled": true}},
    "agent": {"toolprobe": {"mode": "primary",
      "prompt": "use the aleph check and ast tools, then answer DONE",
      "permission": {"edit": "deny", "bash": "deny", "webfetch": "deny", "read": "deny"}}}
  }
  ```
- `PWD=.agent-tmp/e3probe opencode mcp list` -> `aleph connected` (the exe is found through `$PWD`, as the harness already does).
- `PWD=.agent-tmp/e3probe opencode run --pure --agent toolprobe -m opencode-go/deepseek-v4.1-flash --format json '<prompt with a bad program 1 + true>'` (one call).
- `aleph mcp` exposes `[spec, check, test, fmt, ast, explain, edit, tokens, run]`. The model called `aleph_check` and `aleph_ast`; a non-zero exit from the tool is surfaced as `state.status = "error"` but the diagnostic JSON is still in `state.error` (the MCP `run_command` wrapper puts `exit_code`/`stdout` there), so the model sees the diagnostics.

JSON output (`--format json`, one object per line):

| event | what it carries |
|---|---|
| `tool_use` | `part.tool` (`aleph_check`, `aleph_ast`), `part.callID`, `part.state.input.source`, `part.state.error`/result. One event per tool call. |
| `step_start` / `step_finish` | `step_finish.part.tokens = {total,input,output,reasoning,cache{write,read}}` and `part.cost`, per assistant step. |
| `text` | the final answer (`DONE`). |

Observed tokens for that call: step 1 (assistant turn that issued both tool calls) input 11953 / output 90; step 2 (after the tool results came back) input 302 / output 4 / reasoning 198 / cache read 11904. So **tool results are fed back and counted in the next step's input**, and the tool call itself is counted in the step that issues it.

The one caveat for the harness: tokens are per **assistant step**, not per tool call. If a step issues two tool calls (as here), their tokens are shared; to log "each tool call and its tokens" cleanly the condition should prompt one tool call per step, or split the step total proportionally. That is a harness detail, not a blocker.

`parse`: a tool that prints the draft with every call bracketed does **not exist yet**. The nearest existing tool is `ast` (JSON AST with node ids), which is what this probe exposed. A `parse` MCP tool is a small addition to `compiler/src/mcp.rs` (or a `.opencode/tool/parse.ts` custom tool) using exactly the same mechanism; it is not built here because the task says not to build the condition yet.
