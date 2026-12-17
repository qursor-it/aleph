#!/usr/bin/env python3
"""EXP-002 on HumanEval: the same model writes Aleph (with llms.txt) or Python.

Usage:
  humaneval_ab.py run --model BACKEND:NAME --lang aleph|surface|python|racket --out LOG.jsonl
      [--rep N] [--rounds 5] [--only NAME,NAME] [--limit N] [--llms PATH] [--overhead N]
      [--feedback full|bare] [--no-card]
  humaneval_ab.py calibrate --model opencode:NAME     tokens of an empty call
  humaneval_ab.py summary LOG.jsonl [--overhead N]    (default: the log's own overhead)

One session per problem: the model answers, the visible check runs (Aleph:
`aleph check --json`; surface: convert to prefix then the same check; Python:
compile and the prompt's doctests), its output
is fed back, up to --rounds. The session stops at the first answer that
passes the visible check. Hidden tests only score each round; the model never
sees them. A run holds an exclusive `<out>.lock`; a second runner on the same
`--out` stops before its first model call. Problems: the 156 of
humaneval-aleph.jsonl, Python from the original HumanEval
(python/HumanEval.jsonl.gz) for the same task ids.

Backends: opencode:<provider/model> runs `opencode run` with a tool-less agent
(no API key in this process); claude:<model> runs the Claude Code CLI
(`claude -p`, one JSON object per turn); fake:<answers.json> replays answers (tests).
Python 3 standard library only.
"""
import argparse
import fcntl
import gzip
import hashlib
import json
import os
import pathlib
import random
import re
import statistics
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2]
HE = REPO / "experiments" / "benchmarks" / "humaneval"
SURFACE_DIR = REPO / "experiments" / "tools" / "surface"
sys.path.insert(0, str(HE))
sys.path.insert(0, str(SURFACE_DIR))
import evaluate  # noqa: E402
import harness  # noqa: E402
import surface as surface_tool  # noqa: E402

LLMS = REPO / "llms.txt"
SURFACE_LLMS = REPO / "experiments" / "devprobe" / "llms-surface.txt"
RACKET_CARD = REPO / "experiments" / "explore" / "E9-racket-card.txt"
RACKET_DATA = HE / "racket" / "humaneval-rkt.jsonl"
DEFAULT_ALEPH = REPO / "target" / "debug" / "aleph"
DEFAULT_RACKET = pathlib.Path.home() / "opt" / "racket" / "bin" / "racket"


def resolve_aleph():
    """Absolute compiler path; ALEPH may be relative to the caller's cwd (T-136)."""
    return harness.absolute_path(os.environ.get("ALEPH") or str(DEFAULT_ALEPH))


def require_aleph(aleph=None):
    """Absolute executable compiler path, or SystemExit (T-136)."""
    path = harness.require_executable(aleph or ALEPH_BIN)
    evaluate.ALEPH = path
    return path


ALEPH_BIN = resolve_aleph()
evaluate.ALEPH = ALEPH_BIN


def resolve_racket():
    """Absolute Racket path; RACKET may be relative to the caller's cwd (T-145)."""
    return harness.absolute_path(os.environ.get("RACKET") or str(DEFAULT_RACKET))


def require_racket(racket=None):
    """Absolute Racket executable, or SystemExit before any model call (T-145)."""
    path = harness.absolute_path(str(racket or RACKET_BIN))
    if not (os.path.isfile(path) and os.access(path, os.X_OK)):
        raise SystemExit(
            f"RACKET={path} is not an executable file; install Racket or point "
            f"RACKET at the executable's absolute path")
    return path


RACKET_BIN = resolve_racket()

CALIBRATE_MESSAGE = "Reply with only the number 4."
EMPTY_WAITS = (5, 15)  # seconds between retries of an empty (not a service error) answer

FIRST = {
    "aleph": (
        "You are writing code in Aleph. Its complete reference is between the lines.\n"
        "-----\n{llms}-----\n"
        "Complete the function below. Keep its header, doc and ex lines; add the body and any "
        "helper functions (each with at least one ex line).\n"
        "Answer with the complete code in one ```aleph block and nothing else.\n\n{prompt}"
    ),
    "surface": (
        "You are writing code in Aleph's surface syntax. Its complete reference is between the lines.\n"
        "-----\n{llms}-----\n"
        "Complete the function below. Keep its header, doc and ex lines; add the body and any "
        "helper functions (each with at least one ex line).\n"
        "Answer with the complete code in one ```aleph block and nothing else.\n\n{prompt}"
    ),
    "python": (
        "Complete the Python function below. Keep its signature and docstring; add the body "
        "and any imports or helper functions.\n"
        "Answer with the complete code in one ```python block and nothing else.\n\n{prompt}"
    ),
    "racket": (
        "You are writing code in Racket. Its complete reference is between the lines.\n"
        "-----\n{llms}-----\n"
        "Complete the Racket function below. Keep the #lang racket line, the prompt's comments "
        "and examples; add the body and any helper functions.\n"
        "Answer with the complete program in one ```racket block and nothing else.\n\n{prompt}"
    ),
}
# --no-card: the same first message for card-bearing languages without the card (E9).
FIRST_NOCARD = {
    "aleph": (
        "Complete the function below. Keep its header, doc and ex lines; add the body and any "
        "helper functions (each with at least one ex line).\n"
        "Answer with the complete code in one ```aleph block and nothing else.\n\n{prompt}"
    ),
    "surface": (
        "Complete the function below. Keep its header, doc and ex lines; add the body and any "
        "helper functions (each with at least one ex line).\n"
        "Answer with the complete code in one ```aleph block and nothing else.\n\n{prompt}"
    ),
    "racket": (
        "Complete the Racket function below. Keep the #lang racket line, the prompt's comments "
        "and examples; add the body and any helper functions.\n"
        "Answer with the complete program in one ```racket block and nothing else.\n\n{prompt}"
    ),
}
# Later problems of a multi-problem session (--batch): the language card is not sent again.
NEXT = {
    "aleph": ("Next problem, same language and rules as before.\n"
              "Complete the function below. Keep its header, doc and ex lines; add the body and any "
              "helper functions (each with at least one ex line).\n"
              "Answer with the complete code in one ```aleph block and nothing else.\n\n{prompt}"),
    "surface": ("Next problem, same surface syntax and rules as before.\n"
                "Complete the function below. Keep its header, doc and ex lines; add the body and any "
                "helper functions (each with at least one ex line).\n"
                "Answer with the complete code in one ```aleph block and nothing else.\n\n{prompt}"),
    "python": ("Next problem.\nComplete the Python function below. Keep its signature and docstring; add the body "
               "and any imports or helper functions.\nAnswer with the complete code in one ```python block "
               "and nothing else.\n\n{prompt}"),
    "racket": (
        "Next problem, same language and rules as before.\n"
        "Complete the Racket function below. Keep the #lang racket line, the prompt's comments "
        "and examples; add the body and any helper functions.\n"
        "Answer with the complete program in one ```racket block and nothing else.\n\n{prompt}"
    ),
}

FEEDBACK = ("Your code does not pass the checks:\n{output}\n"
            "Fix it. Answer with the complete corrected code in one ```{lang} block and nothing else.")
# EXP-005 ablation: the model learns that the visible check failed, not why.
BARE_OUTPUT = "(details withheld)"

PLAIN_AGENT = {
    "agent": {
        "plain": {
            "description": "plain completion, no tools",
            "mode": "primary",
            "prompt": "You are a programmer. Answer with code only, as asked.",
            "permission": {"edit": "deny", "bash": "deny", "webfetch": "deny"},
            "tools": {t: False for t in ["bash", "edit", "write", "read", "glob", "grep", "list",
                                         "patch", "todowrite", "todoread", "webfetch", "task"]},
        }
    }
}

PY_CHECK = r'''
import ast, re, sys
ns = {}
src = open("solution.py").read()
exec(compile(src, "solution.py", "exec"), ns)
entry = open("entry.txt").read()
doc = ""
for node in ast.walk(ast.parse(open("prompt.txt").read())):
    if isinstance(node, ast.FunctionDef) and node.name == entry:
        doc = ast.get_docstring(node) or ""
# Same examples as the Aleph ex lines: `>>> entry(...)` and the next line (humaneval_to_aleph.py).
lines, failed = doc.splitlines(), 0
for i, line in enumerate(lines):
    m = re.match(r"^\s*>>>\s*(.+)$", line)
    if not m or i + 1 >= len(lines):
        continue
    call, want = m.group(1).strip(), lines[i + 1].strip()
    try:
        node = ast.parse(call, mode="eval").body
        ast.parse(want, mode="eval")
    except SyntaxError:
        continue
    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == entry):
        continue
    try:
        got = eval(call, ns)
        ok = got == eval(want, ns)
    except Exception as e:
        got, ok = f"{type(e).__name__}: {e}", False
    if not ok:
        failed += 1
        print(f"example failed: {call}  expected {want}  found {got!r}")
sys.exit(1 if failed else 0)
'''


PY_DATA = HE / "python" / "humaneval-python.jsonl"


def build_python(mple_dir):
    """Python prompts of MultiPL-E (the ones the Aleph prompts were translated from) with the
    original HumanEval tests, for the 156 Aleph problems."""
    tests = {r["task_id"]: r for r in map(json.loads, gzip.open(HE / "python" / "HumanEval.jsonl.gz", "rt"))}
    with PY_DATA.open("w") as out:
        for line in open(HE / "humaneval-aleph.jsonl", encoding="utf-8"):
            tid = json.loads(line)["original"]
            number = tid.split("/")[1]
            (path,) = pathlib.Path(mple_dir).glob(f"HumanEval_{number}_*.py")
            prompt = path.read_text(encoding="utf-8").split("### Canonical solution below ###")[0]
            out.write(json.dumps({"task_id": tid, "prompt": prompt.rstrip() + "\n",
                                  "entry_point": tests[tid]["entry_point"], "test": tests[tid]["test"]}) + "\n")


def racket_problems():
    """MultiPL-E Racket records by name; the harness keeps the 156 Aleph problems."""
    return {r["name"]: r for r in map(json.loads, RACKET_DATA.open(encoding="utf-8"))}


def problems():
    py = {r["task_id"]: r for r in map(json.loads, PY_DATA.open())}
    racket = racket_problems()
    out = []
    for line in open(HE / "humaneval-aleph.jsonl", encoding="utf-8"):
        al = json.loads(line)
        out.append({"name": al["name"], "task_id": al["original"], "aleph": al,
                    "python": py[al["original"]], "racket": racket[al["name"]]})
    return out


def code_block(text, lang):
    blocks = re.findall(r"```[ \t]*(\w*)[^\n]*\n(.*?)```", text, re.S)
    for tag, body in blocks:
        if tag.lower() == lang:
            return body
    if blocks:
        return blocks[0][1]
    return harness.strip_unclosed_fence(text)


def answer_tag(lang):
    return "aleph" if lang in ("aleph", "surface") else lang


def to_surface_code(code):
    """Convert a complete canonical prefix program to surface syntax with the compiler AST."""
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp, "code.aph")
        path.write_text(code, encoding="utf-8")
        tree = surface_tool.load_ast(str(path), require_aleph())
    return surface_tool.to_surface(code, tree)


def surface_prompt(prob):
    """The problem's Aleph header/doc/ex lines in surface syntax (no body yet)."""
    source = prob["aleph"]["prompt"].rstrip("\n") + "\n nil\n"
    converted = to_surface_code(source)
    lines = converted.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines or lines[-1].strip() != "nil":
        raise RuntimeError("to-surface did not keep the prompt body marker")
    return "\n".join(lines[:-1]) + "\n"


def run_cmd(args, cwd, timeout=20):
    # opencode finds its config through $PWD, which subprocess does not update with cwd
    env = {**os.environ, "PWD": str(cwd)}
    try:
        p = subprocess.run(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           timeout=timeout)
        return p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        return 124, "timeout"


def racket_entry(record):
    """The candidate function name used by a MultiPL-E Racket test record."""
    m = re.search(r"\(let\s*\(\(\s*candidate\s+([^\s()]+)\s*\)\)", record["tests"])
    return m.group(1) if m else None


def racket_doctests(prompt):
    """(call, expected) pairs from the prompt's `;; >>> expr` comment examples."""
    lines = prompt.splitlines()
    pairs = []
    for i, line in enumerate(lines):
        m = re.match(r"^\s*;;\s*>>>\s*(.*?)\s*$", line)
        if not m or i + 1 >= len(lines):
            continue
        expected = re.match(r"^\s*;;\s?(.*?)\s*$", lines[i + 1])
        if not expected or ">>>" in lines[i + 1]:
            continue
        call, want = m.group(1).strip(), expected.group(1).strip()
        if call and want:
            pairs.append((call, want))
    return pairs


def racket_visible_checks(prob):
    """Racket code appended to the model's program: the prompt examples as rackunit checks."""
    rk = prob["racket"]
    lines = ["", "(require rackunit)"]
    entry = racket_entry(rk)
    if entry:
        lines.append(f"(void {entry})")
    for call, want in racket_doctests(rk["prompt"]):
        lines.append(f"(check-equal? {call} {want})")
    return "\n".join(lines) + "\n"


def racket_check_failed(output):
    """Rackunit prints FAILURE/ERROR blocks and exits 0; failures are in the output (T-145)."""
    return re.search(r"(?m)^(FAILURE|ERROR)$", output) is not None


def racket_compile_error(output):
    return re.search(r"read-syntax:|expand:|unbound identifier|bad syntax", output) is not None


def visible_check(lang, code, prob):
    with tempfile.TemporaryDirectory() as tmp:
        if lang == "aleph":
            pathlib.Path(tmp, "solution.aph").write_text(code, encoding="utf-8")
            rc, out = run_cmd([require_aleph(), "check", "solution.aph", "--json"], tmp)
            ok = rc == 0
        elif lang == "racket":
            source = code.rstrip("\n") + "\n" + racket_visible_checks(prob)
            pathlib.Path(tmp, "solution.rkt").write_text(source, encoding="utf-8")
            rc, out = run_cmd([require_racket(), "solution.rkt"], tmp, timeout=10)
            ok = rc == 0 and not racket_check_failed(out)
        else:
            pathlib.Path(tmp, "solution.py").write_text(code, encoding="utf-8")
            pathlib.Path(tmp, "prompt.txt").write_text(prob["python"]["prompt"], encoding="utf-8")
            pathlib.Path(tmp, "entry.txt").write_text(prob["python"]["entry_point"], encoding="utf-8")
            pathlib.Path(tmp, "check.py").write_text(PY_CHECK, encoding="utf-8")
            rc, out = run_cmd([sys.executable, "-I", "check.py"], tmp, timeout=10)
            ok = rc == 0
    return ok, out[:3000]


def with_hidden_aleph(code, record):
    """The model's code with the hidden ex lines inserted after the entry fn header and doc."""
    lines = code.rstrip("\n").split("\n")
    entry = record["entry_point"]
    for i, line in enumerate(lines):
        if line == f"fn {entry}" or line.startswith(f"fn {entry} "):
            j = i + 1
            while j < len(lines) and lines[j].startswith(" doc "):
                j += 1
            hidden = record["tests"].rstrip("\n").split("\n")
            return "\n".join(lines[:j] + hidden + lines[j:]) + "\n"
    return None


def hidden_score(lang, code, prob):
    """pass, wrong or no-compile on the hidden tests."""
    if lang == "aleph":
        source = with_hidden_aleph(code, prob["aleph"])
        evaluate.ALEPH = require_aleph()
        return "no-compile" if source is None else evaluate.run(source)[0]
    if lang == "racket":
        rk = prob["racket"]
        with tempfile.TemporaryDirectory() as tmp:
            src = f"{code.rstrip()}\n\n{rk['tests']}\n"
            pathlib.Path(tmp, "t.rkt").write_text(src, encoding="utf-8")
            rc, out = run_cmd([require_racket(), "t.rkt"], tmp, timeout=10)
        if rc == 0:
            return "wrong" if racket_check_failed(out) else "pass"
        return "no-compile" if racket_compile_error(out) else "wrong"
    py = prob["python"]
    with tempfile.TemporaryDirectory() as tmp:
        src = f"{code}\n\n{py['test']}\n\ncheck({py['entry_point']})\n"
        pathlib.Path(tmp, "t.py").write_text(src, encoding="utf-8")
        try:
            compile(code, "solution.py", "exec")
        except SyntaxError:
            return "no-compile"
        rc, _ = run_cmd([sys.executable, "-I", "t.py"], tmp, timeout=10)
        return "pass" if rc == 0 else "wrong"


class FakeBackend:
    def __init__(self, path):
        self.answers = json.load(open(path))
        self.messages = []

    def start(self):
        self.starts = getattr(self, "starts", 0) + 1

    def send(self, message):
        self.messages.append(message)
        return self.answers.pop(0), {}


class BackendError(Exception):
    """The model service failed; the problem is not recorded so a resumed run retries it."""


class OpencodeBackend:
    def __init__(self, model, workdir):
        self.model, self.workdir, self.session = model, pathlib.Path(workdir), None
        self.workdir.mkdir(parents=True, exist_ok=True)
        (self.workdir / "opencode.json").write_text(json.dumps(PLAIN_AGENT, indent=1))

    def start(self):
        self.session = None

    def send(self, message):
        """One model turn.

        A service error (rc != 0, an `error` in usage) is retried after 30, 60,
        120, 240 s and then raises BackendError. An empty answer with no service
        error is returned after one attempt: `send_with_empty_retry` retries it
        and, if it stays empty, records a failed session instead of aborting.
        """
        prior = self.session
        for retries, wait in enumerate((30, 60, 120, 240, None)):
            text, usage = self._send_once(message)
            if text:
                usage["retries"] = retries
                return text, usage
            self.session = prior  # a failed call must not become the conversation
            usage["retries"] = retries
            if not usage.get("error"):
                return "", usage
            if wait is None:
                raise BackendError(usage.get("error", "empty answer"))
            time.sleep(wait)

    def _send_once(self, message):
        args = ["opencode", "run", "--pure", "--thinking", "--agent", "plain", "-m", self.model,
                "--format", "json"]
        if self.session:
            args += ["-s", self.session]
        rc, out = run_cmd(args + [message], self.workdir, timeout=900)
        text, reasoning = [], []
        usage = {"input": 0, "output": 0, "reasoning": 0, "cache_read": 0, "cache_write": 0, "steps": 0,
                 "cost": 0.0, "reasoning_text": ""}
        for line in out.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            self.session = event.get("sessionID") or self.session
            part = event.get("part", {})
            if event.get("type") == "text":
                text.append(part.get("text", ""))
            elif event.get("type") == "reasoning":
                reasoning.append(part.get("text", ""))
            elif event.get("type") == "step_finish":
                tok = part.get("tokens", {})
                usage["steps"] += 1
                for k in ("input", "output", "reasoning"):
                    usage[k] += tok.get(k, 0)
                usage["cache_read"] += tok.get("cache", {}).get("read", 0)
                usage["cache_write"] += tok.get("cache", {}).get("write", 0)
                usage["cost"] += part.get("cost", 0)  # as reported by opencode (flat-fee plan: list price)
        usage["reasoning_text"] = "".join(reasoning)
        if rc != 0 and not text:
            usage["error"] = out[-500:]
        return "".join(text), usage


class ClaudeBackend:
    """Claude Code CLI backend (`claude -p`), subscription plan.

    Same turn interface and retry policy as OpencodeBackend. Each call prints one
    JSON object; `session_id` is resumed on the next send with `--resume`.
    Anthropic counts thinking inside `output_tokens`, so reasoning is split out.
    """

    SYSTEM_PROMPT = PLAIN_AGENT["agent"]["plain"]["prompt"]

    def __init__(self, model, workdir):
        self.model, self.workdir, self.session = model, pathlib.Path(workdir), None
        self.workdir.mkdir(parents=True, exist_ok=True)

    def start(self):
        self.session = None

    def send(self, message):
        prior = self.session
        for retries, wait in enumerate((30, 60, 120, 240, None)):
            text, usage = self._send_once(message)
            if text:
                usage["retries"] = retries
                return text, usage
            self.session = prior  # a failed call must not become the conversation
            usage["retries"] = retries
            if not usage.get("error"):
                return "", usage
            if wait is None:
                raise BackendError(usage.get("error", "empty answer"))
            time.sleep(wait)

    def _send_once(self, message):
        claude = os.environ.get("CLAUDE_BIN", "claude")
        args = [claude, "-p", "--model", self.model, "--output-format", "json",
                "--tools", "", "--strict-mcp-config", "--setting-sources", "",
                "--system-prompt", self.SYSTEM_PROMPT]
        if self.session:
            args += ["--resume", self.session]
        rc, out = run_cmd(args + [message], self.workdir, timeout=900)
        usage = {"input": 0, "output": 0, "reasoning": 0, "cache_read": 0, "cache_write": 0,
                 "steps": 1, "cost": 0.0, "reasoning_text": ""}
        data = None
        for line in reversed(out.splitlines()):  # run_cmd joins stdout and stderr
            if line.startswith("{"):
                try:
                    data = json.loads(line)
                    break
                except ValueError:
                    continue
        if not isinstance(data, dict):
            usage["error"] = out[-500:]
            return "", usage
        self.session = data.get("session_id") or self.session
        tok = data.get("usage") or {}
        thinking = (tok.get("output_tokens_details") or {}).get("thinking_tokens", 0) or 0
        output = tok.get("output_tokens", 0) or 0
        usage.update({
            "input": tok.get("input_tokens", 0) or 0,
            "cache_read": tok.get("cache_read_input_tokens", 0) or 0,
            "cache_write": tok.get("cache_creation_input_tokens", 0) or 0,
            "reasoning": thinking,
            "output": max(output - thinking, 0),
            "cost": data.get("total_cost_usd", 0.0) or 0.0,
        })
        text = data.get("result") or ""
        if rc != 0 or data.get("is_error"):
            usage["error"] = out[-500:]
            return "", usage
        return text, usage


def make_backend(spec, workdir):
    kind, _, name = spec.partition(":")
    if kind == "fake":
        return FakeBackend(name)
    if kind == "opencode":
        return OpencodeBackend(name, workdir)
    if kind == "claude":
        return ClaudeBackend(name, workdir)
    raise SystemExit(f"unknown backend {kind!r}")


def git_head():
    rc, out = run_cmd(["git", "rev-parse", "--short", "HEAD"], REPO)
    return out.strip() if rc == 0 else "unknown"


def send_with_empty_retry(backend, message):
    """Send a turn, retrying an empty answer after short waits.

    A genuine service error is retried inside the backend and, if it persists,
    raises BackendError (the arm stops, a resumed run retries the problem). An
    answer that comes back empty with no service error is retried here; if it
    stays empty, ("", usage) is returned so the caller records a failed session
    and the run continues with the next problem.
    """
    for wait in EMPTY_WAITS + (None,):
        text, usage = backend.send(message)
        if text:
            return text, usage
        if wait is None:
            return "", usage
        time.sleep(wait)


def session(backend, lang, prob, rounds, llms_path=None, feedback="full", continue_session=False,
            no_card=False):
    if no_card:
        llms = None
    else:
        if llms_path is None:
            if lang == "surface":
                llms_path = SURFACE_LLMS
            elif lang == "racket":
                llms_path = RACKET_CARD
            else:
                llms_path = LLMS
        llms = pathlib.Path(llms_path).read_text(encoding="utf-8")
    prompt = surface_prompt(prob) if lang == "surface" else prob[lang]["prompt"]
    if continue_session:
        message = NEXT[lang].format(prompt=prompt)  # same conversation: the card was given with the first problem
    else:
        if no_card:
            message = FIRST_NOCARD[lang].format(prompt=prompt)
        else:
            message = FIRST[lang].format(llms=llms, prompt=prompt)
        backend.start()
    log = []
    for n in range(1, rounds + 1):
        t0 = time.time()
        text, usage = send_with_empty_retry(backend, message)
        reasoning_text = usage.pop("reasoning_text", "")
        if not text:
            log.append({"round": n, "usage": usage, "reasoning_text": "",
                        "wall_s": round(time.time() - t0, 1), "visible_ok": False,
                        "hidden": "error", "code": "", "check": "",
                        "error": (usage.get("error") or "empty answer")[:500]})
            break
        code = code_block(text, answer_tag(lang))
        prefix = code
        if lang == "surface":
            try:
                prefix = surface_tool.convert(code)
            except surface_tool.SurfaceError as error:
                prefix = None
                out = json.dumps({"error": "surface syntax", "line": error.line,
                                  "col": error.col, "why": error.why}, separators=(",", ":"))
                ok, hidden = False, "no-compile"
            else:
                ok, out = visible_check("aleph", prefix, prob)
                hidden = hidden_score("aleph", prefix, prob)
        else:
            ok, out = visible_check(lang, code, prob)
            hidden = hidden_score(lang, code, prob)
        record = {"round": n, "usage": usage, "reasoning_text": reasoning_text,
                  "wall_s": round(time.time() - t0, 1), "visible_ok": ok,
                  "hidden": hidden, "code": code, "check": "" if ok else out}
        if lang == "surface":
            record["prefix"] = prefix
        log.append(record)
        if ok:
            break
        message = FEEDBACK.format(output=out if feedback == "full" else BARE_OUTPUT, lang=answer_tag(lang))
    return log


def calibrate(backend):
    """Tokens of one minimal call: the per-step prompt overhead to subtract from a log."""
    backend.start()
    _, usage = backend.send(CALIBRATE_MESSAGE)
    return usage.get("input", 0) + usage.get("cache_read", 0) + usage.get("cache_write", 0)


def log_overhead(records):
    """The overhead recorded by `run`; 0 for logs that predate calibration."""
    values = {r["overhead"] for r in records if "overhead" in r}
    if len(values) > 1:
        raise SystemExit(f"log has more than one overhead: {sorted(values)}")
    return values.pop() if values else 0


def lock_output(out):
    """Exclusive lock on <out>.lock so two runners never append to one log (T-126).

    A run holds it until it returns; a second run on the same --out stops
    before its first model call instead of interleaving sessions.
    """
    lock_path = pathlib.Path(str(out) + ".lock")
    handle = lock_path.open("a")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        raise SystemExit(f"another runner holds {lock_path}; refusing to write {out}")
    return handle


def unlock_output(handle):
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    finally:
        handle.close()


def cmd_run(a):
    out = pathlib.Path(a.out)
    lock = lock_output(out)
    try:
        _run_arm(a, out)
    finally:
        unlock_output(lock)


def _run_arm(a, out):
    if a.lang in ("aleph", "surface"):
        require_aleph()
    elif a.lang == "racket":
        require_racket()
    no_card = getattr(a, "no_card", False)
    if no_card and a.lang == "python":
        raise SystemExit("--no-card applies to languages with a card, not --lang python")
    if no_card:
        llms_path = None
    elif a.llms:
        llms_path = pathlib.Path(a.llms)
    elif a.lang == "surface":
        llms_path = SURFACE_LLMS
    elif a.lang == "racket":
        llms_path = RACKET_CARD
    else:
        llms_path = LLMS
    done = set()
    logged_chunks = {}
    if out.exists():
        for r in map(json.loads, out.open()):
            done.add((r["name"], r["lang"], r["rep"]))
            if "chunk" in r:
                logged_chunks.setdefault((r["lang"], r["rep"]), set()).add(r["chunk"])
    backend = make_backend(a.model, REPO / ".agent-tmp" / "exp002-oc")
    probs = problems()
    if a.only:
        probs = [p for p in probs if p["name"] in a.only.split(",")]
    if a.limit:
        probs = probs[: a.limit]
    overhead = getattr(a, "overhead", None)
    if overhead is None:
        overhead = calibrate(backend)
    feedback = getattr(a, "feedback", "full")
    llms_sha = hashlib.sha256(llms_path.read_bytes()).hexdigest()[:16] if llms_path else None
    meta = {"commit": git_head(), "llms_sha256": llms_sha, "overhead": overhead}
    if feedback != "full":
        meta["feedback"] = feedback  # absent in older logs means full
    if no_card:
        meta["no_card"] = True  # E9 Racket no-card arm; llms_sha256 is null
    batch = getattr(a, "batch", 1) or 1
    if batch > 1:
        meta["batch"] = batch  # absent in older logs means one problem per session
    natural_max = (len(probs) - 1) // batch if probs and batch > 1 else 0
    position, natural_chunk, chunk, restarted = 0, -1, -1, False
    for i, prob in enumerate(probs):
        if (prob["name"], a.lang, a.rep) in done:
            continue
        if batch > 1:
            natural = i // batch
            if natural != natural_chunk:
                natural_chunk, restarted = natural, False
                seen = logged_chunks.setdefault((a.lang, a.rep), set())
                if natural in seen:
                    # Resuming a chunk in the middle: its earlier problems stay in the
                    # conversation we cannot replay, so the rest gets a fresh chunk id
                    # instead of overlapping its positions. Ids stay clear of every
                    # natural id of this run, and the record says the chunk restarted.
                    chunk = max(seen | {natural_max}) + 1
                    seen.add(chunk)
                    restarted = True
                else:
                    chunk = natural
                position = 0  # a new conversation every `batch` problems
        rounds = session(backend, a.lang, prob, a.rounds, llms_path=llms_path, feedback=feedback,
                         continue_session=batch > 1 and position > 0, no_card=no_card)
        rec = {"exp": "EXP-002", "bench": "humaneval", "name": prob["name"], "task_id": prob["task_id"],
               "lang": a.lang, "model": a.model, "rep": a.rep, **meta, "rounds": rounds,
               "first": rounds[0]["hidden"], "final": rounds[-1]["hidden"]}
        if rounds[-1].get("error"):
            rec["error"] = rounds[-1]["error"]
        if batch > 1:
            rec["chunk"], rec["position"] = chunk, position
            if restarted:
                rec["chunk_restarted"] = True
            position += 1
        with out.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        print(f"{prob['name']:28} {a.lang:6} rounds {len(rounds)} first {rec['first']:10} final {rec['final']}",
              flush=True)


def cmd_calibrate(a):
    backend = make_backend(a.model, REPO / ".agent-tmp" / "exp002-oc")
    print(calibrate(backend))


def summarize(records, overhead=0):
    rows = {}
    for r in records:
        s = rows.setdefault(r["lang"], {"n": 0, "first": 0, "final": 0, "rounds": 0, "new_in": 0, "out": 0,
                                        "calls": 0, "chars": 0, "reasoning": 0})
        s["n"] += 1
        s["first"] += r["first"] == "pass"
        s["final"] += r["final"] == "pass"
        s["rounds"] += len(r["rounds"])
        s["chars"] += len(r["rounds"][-1]["code"])
        for rd in r["rounds"]:
            u = rd["usage"]
            s["calls"] += u.get("steps", 1)
            s["new_in"] += u.get("input", 0) + u.get("cache_read", 0) + u.get("cache_write", 0)
            s["out"] += u.get("output", 0) + u.get("reasoning", 0)
            s["reasoning"] += u.get("reasoning", 0)
    lines = []
    for lang, s in sorted(rows.items()):
        net_in = s["new_in"] - overhead * s["calls"]
        solved = max(s["final"], 1)
        lines.append(f"{lang:6} n {s['n']} pass@1 {s['first'] / s['n']:.3f} final {s['final'] / s['n']:.3f} "
                     f"rounds {s['rounds'] / s['n']:.2f} input-net {net_in} output {s['out']} (reasoning {s['reasoning']}) "
                     f"tokens/solved {(net_in + s['out']) / solved:.0f} out/solved {s['out'] / solved:.0f} "
                     f"final-code chars {s['chars'] / s['n']:.0f}")
    return lines


def session_tokens(rec, overhead):
    """Net input (system prompt removed, spec kept), output and reasoning of one session."""
    net = out = reas = 0
    for rd in rec["rounds"]:
        u = rd["usage"]
        net += u.get("input", 0) + u.get("cache_read", 0) + u.get("cache_write", 0) - overhead * u.get("steps", 1)
        out += u.get("output", 0)
        reas += u.get("reasoning", 0)
    return net, out, reas


def result_metrics(records, overhead, resamples=2000, seed=0):
    """EXP-002 metrics per language, gaps with 95% bootstrap intervals resampling problems.

    One-sided logs (a run with one language) report that language's metrics only; the
    aleph/python gap and ratio need both languages and are skipped when one is absent.
    """
    by = {}
    for r in records:
        by.setdefault(r["name"], {}).setdefault(r["lang"], []).append(r)
    langs = sorted({lang for v in by.values() for lang in v})
    paired = "aleph" in langs and "python" in langs
    names = sorted(n for n, v in by.items() if "aleph" in v and "python" in v) if paired else sorted(by)
    if not names:
        names = sorted(by)

    def stats(sample):
        acc = {}
        for n in sample:
            for lang, recs in by[n].items():
                a = acc.setdefault(lang, {"n": 0, "first": 0, "final": 0, "rounds": 0, "tokens": 0})
                for r in recs:
                    a["n"] += 1
                    a["first"] += r["first"] == "pass"
                    a["final"] += r["final"] == "pass"
                    a["rounds"] += len(r["rounds"])
                    a["tokens"] += sum(session_tokens(r, overhead))
        out = {}
        for lang, a in acc.items():
            if a["n"]:
                out[lang] = {"pass@1": a["first"] / a["n"], "pass_final": a["final"] / a["n"],
                             "rounds": a["rounds"] / a["n"], "tokens_per_solved": a["tokens"] / max(a["final"], 1)}
        return out

    point = stats(names)
    rng = random.Random(seed)
    boots = [stats([rng.choice(names) for _ in names]) for _ in range(resamples)] if names else []

    def ci(f):
        vals = sorted(f(b) for b in boots)
        return [round(vals[int(0.025 * len(vals))], 4), round(vals[int(0.975 * len(vals)) - 1], 4)]

    lang_order = [l for l in ("python", "aleph", "racket") if l in point] + sorted(
        l for l in point if l not in ("python", "aleph", "racket"))
    metrics = []
    for key, unit in (("pass@1", "share"), ("pass_final", "share"), ("rounds", "rounds"),
                      ("tokens_per_solved", "tokens")):
        for lang in lang_order:
            metrics.append({"name": key, "value": round(point[lang][key], 4), "unit": unit, "condition": lang})
        if not (paired and "aleph" in point and "python" in point):
            continue
        if unit == "tokens":
            metrics.append({"name": key + " ratio aleph/python",
                            "value": round(point["aleph"][key] / point["python"][key], 3), "unit": "ratio",
                            "ci95": ci(lambda b: b["aleph"][key] / b["python"][key])})
        else:
            metrics.append({"name": key + " gap aleph-python", "value": round(point["aleph"][key] - point["python"][key], 4),
                            "unit": unit, "ci95": ci(lambda b: b["aleph"][key] - b["python"][key])})
    for lang in lang_order:
        rows = [session_tokens(r, overhead) for n in names for r in by[n].get(lang, [])]
        for i, part in enumerate(("net input", "output", "reasoning")):
            metrics.append({"name": f"median {part} tokens per session", "value": statistics.median(t[i] for t in rows),
                            "unit": "tokens", "condition": lang})
        walls = [sum(rd["wall_s"] for rd in r["rounds"]) for n in names for r in by[n].get(lang, [])]
        metrics.append({"name": "median wall-clock per session", "value": statistics.median(walls), "unit": "s",
                        "condition": lang})
    return metrics


def main(argv=None):
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--model", required=True)
    r.add_argument("--lang", required=True, choices=["aleph", "surface", "python", "racket"])
    r.add_argument("--out", required=True)
    r.add_argument("--rep", type=int, default=1)
    r.add_argument("--rounds", type=int, default=5)
    r.add_argument("--only")
    r.add_argument("--limit", type=int)
    r.add_argument("--llms",
                   help="card file sent to the model (default: llms.txt, surface card or Racket card)")
    r.add_argument("--no-card", action="store_true",
                   help="omit the language card from the first message (E9 Racket no-card arm)")
    r.add_argument("--overhead", type=int, help="skip calibration and use this per-call overhead")
    r.add_argument("--batch", type=int, default=1,
                   help="problems per conversation: the card is sent with the first only (E6)")
    r.add_argument("--feedback", choices=["full", "bare"], default="full",
                   help="bare: say only that the visible check failed (EXP-005 ablation)")
    b = sub.add_parser("build-python")
    b.add_argument("mple_dir")
    c = sub.add_parser("calibrate")
    c.add_argument("--model", required=True)
    s = sub.add_parser("summary")
    s.add_argument("log")
    s.add_argument("--overhead", type=int, default=None,
                   help="per-call overhead (default: the value recorded in the log)")
    m = sub.add_parser("metrics")
    m.add_argument("log")
    m.add_argument("--overhead", type=int, default=None,
                   help="per-call overhead (default: the value recorded in the log)")
    a = p.parse_args(argv)
    if a.cmd == "run":
        cmd_run(a)
    elif a.cmd == "build-python":
        build_python(a.mple_dir)
    elif a.cmd == "calibrate":
        cmd_calibrate(a)
    else:
        with open(a.log) as f:
            records = [json.loads(line) for line in f if line.strip()]
        overhead = a.overhead if a.overhead is not None else log_overhead(records)
        if a.cmd == "metrics":
            print(json.dumps(result_metrics(records, overhead), indent=1))
        else:
            print("\n".join(summarize(records, overhead)))


if __name__ == "__main__":
    main()
