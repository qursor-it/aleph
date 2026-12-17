#!/usr/bin/env python3
"""E7: do the paid Python programs run unchanged in Monty?

Usage:
  ~/opt/monty-venv/bin/python monty_compat.py run
      [--log LOG ...] [--hard-log LOG ...] [--out REPORT.json]
      [--markdown REPORT.md] [--workers N] [--timeout SECONDS]
      [--tasks-dir DIR] [--humaneval-data FILE]

Reads the first-round and final Python programs of the HumanEval C1 logs
(EXP-005 Claude arms and the DeepSeek EXP-002 python log) and of the hard-suite
python arm, scores each program under CPython and under Monty (pydantic-monty),
and reports compatibility per source log and pooled. HumanEval is the pure-code
count; the hard suite is counted separately because its programs need host I/O.

Python 3 standard library at import; pydantic_monty is imported only by the run
step. See README.md.
"""
import argparse
import ast
import builtins
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2]
HE_DATA = REPO / "experiments" / "benchmarks" / "humaneval" / "python" / "humaneval-python.jsonl"
HARD_TASKS = REPO / "experiments" / "tasks" / "EXP-005-hard"
SUITE_DIR = REPO / "experiments" / "tools" / "suite"
RESULTS = REPO / "experiments" / "results"

DEFAULT_LOGS = [
    RESULTS / "EXP-005-haiku55-python-r1.jsonl",
    RESULTS / "EXP-005-haiku55-python-r2.jsonl",
    RESULTS / "EXP-005-haiku55-python-r3.jsonl",
    RESULTS / "EXP-005-sonnet55-python-r1.jsonl",
    RESULTS / "EXP-005-sonnet55-python-r2.jsonl",
    RESULTS / "EXP-005-sonnet55-python-r3.jsonl",
    RESULTS / "EXP-002-humaneval.jsonl",
]
DEFAULT_HARD_LOGS = [RESULTS / "EXP-005-hard-deepseek-python.jsonl"]

KINDS = ("first", "final")
CRITERION = Fraction(95, 100)
IO_EXCEPTIONS = {
    "PermissionError",
    "FileNotFoundError",
    "IsADirectoryError",
    "NotADirectoryError",
    "OSError",
}


def load_humaneval_problems(path=HE_DATA):
    """task_id -> {prompt, entry_point, test} from the built HumanEval python data."""
    problems = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            problems[record["task_id"]] = record
    return problems


def humaneval_source(code, problem):
    """The exact hidden-test source humaneval_ab.hidden_score builds for python."""
    return f"{code}\n\n{problem['test']}\n\ncheck({problem['entry_point']})\n"


def cpython_passes_humaneval(code, problem, timeout=10, python_bin="python3"):
    """Does the program compile and pass the hidden tests under CPython?"""
    try:
        compile(code, "solution.py", "exec")
    except (SyntaxError, ValueError):
        return False
    source = humaneval_source(code, problem)
    with tempfile.TemporaryDirectory() as directory:
        work = pathlib.Path(directory)
        (work / "t.py").write_text(source, encoding="utf-8")
        try:
            proc = subprocess.run(
                [python_bin, "-I", "t.py"],
                cwd=work,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return False
        return proc.returncode == 0


def _suite_module():
    if str(SUITE_DIR) not in sys.path:
        sys.path.insert(0, str(SUITE_DIR))
    import suite  # noqa: E402  (path set above)

    return suite


def hard_cpython_passes(task_dir, code):
    """Does the program pass the task's hidden tests under CPython (via suite.py)?"""
    suite = _suite_module()
    with tempfile.TemporaryDirectory() as directory:
        program = pathlib.Path(directory) / "solution.py"
        program.write_text(code, encoding="utf-8")
        results = suite.run_tests(task_dir, "python", program)
    return all(result["passed"] for result in results)


def first_line(text):
    stripped = (text or "").strip()
    return stripped.splitlines()[0] if stripped else ""


def classify_failure(kind, inner, message, timed_out=False):
    """Map a Monty failure to (cause, detail) without importing pydantic_monty.

    kind: the raised error's class name; inner: the wrapped Python exception's
    class name (or ""); message: str(error)."""
    line = first_line(message)
    if kind == "MontySyntaxError":
        return "unsupported syntax", line
    if kind == "MontyTypingError":
        return "typing error", line
    if timed_out or inner == "TimeoutError" or line.startswith("TimeoutError"):
        return "timeout", line
    if kind == "MontyRuntimeError":
        if inner == "ModuleNotFoundError" or line.startswith("ModuleNotFoundError"):
            return "missing stdlib module", line
        if inner in IO_EXCEPTIONS or line.startswith(("PermissionError", "FileNotFoundError")):
            return "I/O", line
        if inner == "NotImplementedError" and "syntax parser does not yet support" in message:
            return "unsupported syntax", line
        if inner == "NameError":
            match = re.search(r"name '([^']+)' is not defined", message)
            if match and hasattr(builtins, match.group(1)):
                return "missing builtin", line
            return "other runtime error", line
        if inner == "AssertionError":
            return "tests failed", line
        return "other runtime error", line
    if kind in ("MontyCrashedError", "MontyDisconnectError", "MontyShutdown"):
        return "worker crash", line
    return "other error", line


def classify_monty_error(error):
    """Classify a pydantic_monty error by duck typing (no import needed)."""
    kind = type(error).__name__
    inner = ""
    exception_method = getattr(error, "exception", None)
    if callable(exception_method):
        try:
            inner = type(exception_method()).__name__
        except Exception:
            inner = ""
    return classify_failure(
        kind, inner, str(error), timed_out=bool(getattr(error, "timed_out", False))
    )


def requires_host_io(code):
    """True when a program reads files, stdin, argv or other host I/O."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        markers = ("open(", "input(", "sys.argv", "sys.stdin", "sys.stdout", "sys.stderr")
        return any(marker in code for marker in markers) or bool(
            re.search(r"\b(?:os|pathlib|shutil|subprocess)\.", code)
        )
    io_modules = {"os", "pathlib", "shutil", "subprocess"}
    module_aliases = {}
    from_aliases = set()
    sys_names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                bound = alias.asname or root
                if root in io_modules:
                    module_aliases[bound] = root
                elif root == "sys":
                    sys_names.add(bound)
        elif isinstance(node, ast.ImportFrom) and node.module:
            root = node.module.split(".")[0]
            for alias in node.names:
                bound = alias.asname or alias.name
                if root in io_modules:
                    from_aliases.add(bound)
                elif root == "sys" and alias.name in ("argv", "stdin", "stdout", "stderr"):
                    from_aliases.add(bound)

    def root_name(node):
        while isinstance(node, (ast.Attribute, ast.Subscript, ast.Call)):
            if isinstance(node, ast.Attribute):
                node = node.value
            elif isinstance(node, ast.Subscript):
                node = node.value
            else:
                node = node.func
        return node.id if isinstance(node, ast.Name) else None

    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in ("open", "input"):
                return True
        if isinstance(node, ast.Name) and node.id in from_aliases:
            return True
        if isinstance(node, ast.Attribute) or isinstance(node, ast.Name):
            root = node
            attr = None
            if isinstance(node, ast.Attribute):
                attr = node.attr
            name = root_name(node)
            if name in module_aliases:
                return True
            if name in sys_names and attr in ("argv", "stdin", "stdout", "stderr"):
                return True
            if isinstance(node, ast.Name) and node.id in ("sys", "__file__"):
                if node.id == "__file__":
                    return True
    return False


def load_humaneval_log(path):
    """Python sessions of one humaneval log, sorted by (task_id, rep)."""
    entries = []
    seen = set()
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("lang") not in (None, "python"):
                continue
            rounds = record.get("rounds") or []
            if not rounds:
                continue
            key = (record["name"], record.get("rep", 1))
            if key in seen:
                raise ValueError(f"{path}: duplicate session {key}")
            seen.add(key)
            entries.append(
                {
                    "name": record["name"],
                    "task_id": record["task_id"],
                    "rep": record.get("rep", 1),
                    "first": {
                        "code": rounds[0].get("code", ""),
                        "logged_pass": record.get("first") == "pass",
                    },
                    "final": {
                        "code": rounds[-1].get("code", ""),
                        "logged_pass": record.get("final") == "pass",
                    },
                }
            )
    entries.sort(key=lambda entry: (entry["task_id"], entry["rep"], entry["name"]))
    return entries


def load_hard_log(path):
    """One entry per (task, seed) of a run-suite log; first and final round programs."""
    blackboard = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("event") != "round":
                continue
            if record.get("condition") not in (None, "python"):
                continue
            key = (record["task"], record["seed"])
            blackboard.setdefault(key, []).append(record)
    entries = []
    for (task, seed), rounds in sorted(blackboard.items()):
        rounds.sort(key=lambda record: record["round"])
        numbers = [record["round"] for record in rounds]
        if len(numbers) != len(set(numbers)):
            raise ValueError(f"{path}: duplicate round numbers for {task} seed {seed}")
        entries.append(
            {
                "task": task,
                "seed": seed,
                "first": {
                    "code": rounds[0].get("program", ""),
                    "logged_pass": bool(rounds[0].get("passed")),
                },
                "final": {
                    "code": rounds[-1].get("program", ""),
                    "logged_pass": bool(rounds[-1].get("passed")),
                },
            }
        )
    return entries


class MontyRunner:
    """pydantic_monty adapter: one fresh session per program."""

    def __init__(self, workers=2, timeout=10, request_timeout=None):
        import pydantic_monty as pm  # imported only when running Monty

        self.pm = pm
        self.version = getattr(pm, "__version__", None)
        self.workers = workers
        self.timeout = timeout
        self.request_timeout = request_timeout if request_timeout is not None else timeout + 10
        self.pool = None

    def __enter__(self):
        self.pool = self.pm.Monty(
            min_processes=1,
            max_processes=self.workers,
            request_timeout=self.request_timeout,
        )
        self.pool.__enter__()
        return self

    def __exit__(self, *exc_info):
        return self.pool.__exit__(*exc_info)

    def run_program(self, code):
        """Run code in a fresh session. Returns (outcome, cause, detail)."""
        pm = self.pm
        with self.pool.checkout(limits={"max_feed_duration_secs": self.timeout}) as session:
            collector = pm.CollectString()
            try:
                session.feed_run(code, print_callback=collector)
                return "pass", "", ""
            except pm.MontyError as error:
                cause, detail = classify_monty_error(error)
                if cause == "tests failed":
                    return "tests_failed", cause, detail
                return "refused", cause, detail
            except TimeoutError as error:
                cause, detail = classify_failure("TimeoutError", "TimeoutError", str(error))
                return "refused", cause, detail

    def run_humaneval(self, code, problem):
        """Run the program with its hidden tests. Returns (outcome, cause, detail)."""
        return self.run_program(humaneval_source(code, problem))


def _compatibility(passed, total):
    if not total:
        return None
    return round(passed / total, 6)


def _meets_criterion(passed, total):
    return total > 0 and Fraction(passed, total) >= CRITERION


def _sorted_counts(counts):
    return {key: counts[key] for key in sorted(counts, key=lambda key: (-counts[key], key))}


def _empty_he_stats(n=0):
    return {
        "n": n,
        "cpython_pass": 0,
        "monty_pass": 0,
        "tests_failed": 0,
        "cpython_mismatches": 0,
        "causes": {},
        "failures": [],
        "tests_failed_programs": [],
        "compatibility": None,
    }


def _empty_hard_stats(n=0):
    return {
        "n": n,
        "cpython_pass": 0,
        "monty_pass": 0,
        "needs_host_io": 0,
        "requires_host_io": 0,
        "tests_failed": 0,
        "cpython_mismatches": 0,
        "causes": {},
        "failures": [],
    }


def _merge_he_stats(target, source):
    for key in ("n", "cpython_pass", "monty_pass", "tests_failed", "cpython_mismatches"):
        target[key] += source[key]
    for cause, count in source["causes"].items():
        target["causes"][cause] = target["causes"].get(cause, 0) + count
    target["failures"].extend(source["failures"])
    target["tests_failed_programs"].extend(source["tests_failed_programs"])


def _merge_hard_stats(target, source):
    for key in (
        "n",
        "cpython_pass",
        "monty_pass",
        "needs_host_io",
        "requires_host_io",
        "tests_failed",
        "cpython_mismatches",
    ):
        target[key] += source[key]
    for cause, count in source["causes"].items():
        target["causes"][cause] = target["causes"].get(cause, 0) + count
    target["failures"].extend(source["failures"])


def analyze_humaneval(logs, problems, cpython_runner, monty_runner):
    """Per-log and pooled first/final compatibility counts for the HumanEval logs."""
    cpython_cache = {}
    monty_cache = {}
    log_reports = []
    pooled = {kind: _empty_he_stats() for kind in KINDS}
    for log_path in logs:
        path = pathlib.Path(log_path)
        entries = load_humaneval_log(path)
        log_report = {"log": path.name, "kinds": {}}
        for kind in KINDS:
            stats = _empty_he_stats(len(entries))
            for entry in entries:
                code = entry[kind]["code"]
                problem = problems[entry["task_id"]]
                key = (entry["task_id"], code)
                if key not in cpython_cache:
                    cpython_cache[key] = bool(cpython_runner(code, problem))
                cpython_ok = cpython_cache[key]
                if cpython_ok != entry[kind]["logged_pass"]:
                    stats["cpython_mismatches"] += 1
                if not cpython_ok:
                    continue
                stats["cpython_pass"] += 1
                if key not in monty_cache:
                    monty_cache[key] = tuple(monty_runner.run_humaneval(code, problem))
                outcome, cause, detail = monty_cache[key]
                if outcome == "pass":
                    stats["monty_pass"] += 1
                elif outcome == "tests_failed":
                    stats["tests_failed"] += 1
                    stats["tests_failed_programs"].append(
                        {"name": entry["name"], "rep": entry["rep"], "detail": detail}
                    )
                else:
                    stats["causes"][cause] = stats["causes"].get(cause, 0) + 1
                    stats["failures"].append(
                        {
                            "name": entry["name"],
                            "rep": entry["rep"],
                            "cause": cause,
                            "detail": detail,
                        }
                    )
            stats["causes"] = _sorted_counts(stats["causes"])
            stats["compatibility"] = _compatibility(stats["monty_pass"], stats["cpython_pass"])
            log_report["kinds"][kind] = stats
            _merge_he_stats(pooled[kind], stats)
        log_reports.append(log_report)
    for kind in KINDS:
        pooled[kind]["causes"] = _sorted_counts(pooled[kind]["causes"])
        pooled[kind]["compatibility"] = _compatibility(
            pooled[kind]["monty_pass"], pooled[kind]["cpython_pass"]
        )
    criterion = {
        "threshold": float(CRITERION),
        "first": _meets_criterion(pooled["first"]["monty_pass"], pooled["first"]["cpython_pass"]),
        "final": _meets_criterion(pooled["final"]["monty_pass"], pooled["final"]["cpython_pass"]),
    }
    criterion["met"] = criterion["first"] and criterion["final"]
    return {"logs": log_reports, "pooled": pooled, "criterion": criterion}


def analyze_hard(logs, tasks_dir, cpython_runner, monty_runner, requires_runner=None):
    """Per-log and pooled hard-suite counts, separate from the 95% criterion."""
    requires_fn = requires_runner or requires_host_io
    cpython_cache = {}
    monty_cache = {}
    log_reports = []
    pooled = {kind: _empty_hard_stats() for kind in KINDS}
    for log_path in logs:
        path = pathlib.Path(log_path)
        entries = load_hard_log(path)
        log_report = {"log": path.name, "kinds": {}}
        for kind in KINDS:
            stats = _empty_hard_stats(len(entries))
            for entry in entries:
                task = entry["task"]
                code = entry[kind]["code"]
                task_dir = pathlib.Path(tasks_dir) / task
                key = (task, code)
                if key not in cpython_cache:
                    cpython_cache[key] = bool(cpython_runner(task_dir, code))
                cpython_ok = cpython_cache[key]
                if cpython_ok != entry[kind]["logged_pass"]:
                    stats["cpython_mismatches"] += 1
                if not cpython_ok:
                    continue
                stats["cpython_pass"] += 1
                needs_host = bool(requires_fn(code))
                if needs_host:
                    stats["requires_host_io"] += 1
                if key not in monty_cache:
                    monty_cache[key] = tuple(monty_runner.run_program(code))
                outcome, cause, detail = monty_cache[key]
                if needs_host:
                    stats["needs_host_io"] += 1
                    label = cause if outcome != "pass" else "no host inputs"
                    stats["causes"][label] = stats["causes"].get(label, 0) + 1
                    if outcome == "tests_failed":
                        stats["tests_failed"] += 1
                    stats["failures"].append(
                        {
                            "task": task,
                            "seed": entry["seed"],
                            "cause": label,
                            "detail": detail,
                            "monty_outcome": outcome,
                        }
                    )
                elif outcome == "pass":
                    stats["monty_pass"] += 1
                elif outcome == "tests_failed":
                    stats["tests_failed"] += 1
                    stats["failures"].append(
                        {
                            "task": task,
                            "seed": entry["seed"],
                            "cause": cause,
                            "detail": detail,
                            "monty_outcome": outcome,
                        }
                    )
                else:
                    stats["causes"][cause] = stats["causes"].get(cause, 0) + 1
                    stats["failures"].append(
                        {
                            "task": task,
                            "seed": entry["seed"],
                            "cause": cause,
                            "detail": detail,
                            "monty_outcome": outcome,
                        }
                    )
            stats["causes"] = _sorted_counts(stats["causes"])
            log_report["kinds"][kind] = stats
            _merge_hard_stats(pooled[kind], stats)
        log_reports.append(log_report)
    for kind in KINDS:
        pooled[kind]["causes"] = _sorted_counts(pooled[kind]["causes"])
    return {"logs": log_reports, "pooled": pooled}


def build_report(
    human_logs,
    hard_logs,
    problems,
    tasks_dir,
    monty_runner,
    cpython_he=None,
    cpython_hard=None,
    timeout=10,
):
    if cpython_he is None:
        cpython_he = lambda code, problem: cpython_passes_humaneval(code, problem, timeout=timeout)
    if cpython_hard is None:
        cpython_hard = hard_cpython_passes
    report = {
        "tool": "monty_compat",
        "monty_version": getattr(monty_runner, "version", None),
        "humaneval": analyze_humaneval(human_logs, problems, cpython_he, monty_runner),
    }
    if hard_logs:
        report["hard"] = analyze_hard(hard_logs, tasks_dir, cpython_hard, monty_runner)
    return report


def _percent(stats):
    compatibility = stats.get("compatibility")
    return "-" if compatibility is None else f"{100 * compatibility:.2f}%"


def _causes_text(counts):
    if not counts:
        return "-"
    return "; ".join(f"{cause} {count}" for cause, count in counts.items())


def render_markdown(report):
    lines = ["# E7 Monty compatibility", ""]
    version = report.get("monty_version") or "unknown"
    lines.append(f"Monty version: {version}.")
    lines.append(
        "Criterion: at least 95% of the CPython-passing HumanEval programs also pass in "
        "Monty, both for first-round and for final programs."
    )
    lines.extend(["", "## HumanEval (pure code)", ""])
    lines.append("| log | kind | n | CPython pass | Monty pass | compatibility | refusals by cause |")
    lines.append("|---|---|---:|---:|---:|---:|---|")
    humaneval = report["humaneval"]
    for log in humaneval["logs"]:
        for kind in KINDS:
            stats = log["kinds"][kind]
            lines.append(
                f"| {log['log']} | {kind} | {stats['n']} | {stats['cpython_pass']} | "
                f"{stats['monty_pass']} | {_percent(stats)} | {_causes_text(stats['causes'])} |"
            )
    for kind in KINDS:
        stats = humaneval["pooled"][kind]
        lines.append(
            f"| **pooled** | {kind} | {stats['n']} | {stats['cpython_pass']} | "
            f"{stats['monty_pass']} | {_percent(stats)} | {_causes_text(stats['causes'])} |"
        )
    criterion = humaneval["criterion"]
    lines.append("")
    lines.append(
        "Criterion: first "
        + ("holds" if criterion["first"] else "does not hold")
        + ", final "
        + ("holds" if criterion["final"] else "does not hold")
        + (" -> MET." if criterion["met"] else " -> NOT MET.")
    )
    for kind in KINDS:
        stats = humaneval["pooled"][kind]
        if stats["tests_failed"] or stats["cpython_mismatches"]:
            lines.append(
                f"Note ({kind}): tests_failed {stats['tests_failed']}, "
                f"CPython/log mismatches {stats['cpython_mismatches']}."
            )

    grouped = {kind: {} for kind in KINDS}
    for kind in KINDS:
        for failure in humaneval["pooled"][kind]["failures"]:
            key = (failure["cause"], failure["detail"])
            grouped[kind][key] = grouped[kind].get(key, 0) + 1
    lines.extend(["", "### Monty refusals by cause (pooled HumanEval)", ""])
    lines.append("| cause | detail | first | final |")
    lines.append("|---|---|---:|---:|")
    keys = set(grouped["first"]) | set(grouped["final"])
    for cause, detail in sorted(keys, key=lambda key: (-(grouped["first"].get(key, 0) + grouped["final"].get(key, 0)), key)):
        lines.append(
            f"| {cause} | {detail.replace('|', '/')} | {grouped['first'].get((cause, detail), 0)} | "
            f"{grouped['final'].get((cause, detail), 0)} |"
        )
    lines.extend(["", "### Refused programs (pooled HumanEval)", ""])
    lines.append("| kind | program | rep | cause | detail |")
    lines.append("|---|---|---:|---|---|")
    for kind in KINDS:
        for failure in humaneval["pooled"][kind]["failures"]:
            lines.append(
                f"| {kind} | {failure['name']} | {failure['rep']} | {failure['cause']} | "
                f"{failure['detail'].replace('|', '/')} |"
            )

    hard = report.get("hard")
    if hard:
        lines.extend(["", "## Hard suite (counted separately, not in the 95% criterion)", ""])
        lines.append(
            "The hard-suite programs read input files or sys.argv. They are counted separately: "
            "programs that need host I/O are not pure-code problems; when Monty refuses them "
            "without host I/O they are reported as needs host I/O, with the first refusal cause."
        )
        lines.append("")
        lines.append(
            "| log | kind | n | CPython pass | Monty pass | requires host I/O | "
            "needs host I/O | refusal causes |"
        )
        lines.append("|---|---|---:|---:|---:|---:|---:|---|")
        for log in hard["logs"]:
            for kind in KINDS:
                stats = log["kinds"][kind]
                lines.append(
                    f"| {log['log']} | {kind} | {stats['n']} | {stats['cpython_pass']} | "
                    f"{stats['monty_pass']} | {stats['requires_host_io']} | "
                    f"{stats['needs_host_io']} | {_causes_text(stats['causes'])} |"
                )
        for kind in KINDS:
            stats = hard["pooled"][kind]
            lines.append(
                f"| **pooled** | {kind} | {stats['n']} | {stats['cpython_pass']} | "
                f"{stats['monty_pass']} | {stats['requires_host_io']} | "
                f"{stats['needs_host_io']} | {_causes_text(stats['causes'])} |"
            )
        hard_grouped = {kind: {} for kind in KINDS}
        for kind in KINDS:
            for failure in hard["pooled"][kind]["failures"]:
                key = (failure["cause"], failure["detail"])
                hard_grouped[kind][key] = hard_grouped[kind].get(key, 0) + 1
        keys = set(hard_grouped["first"]) | set(hard_grouped["final"])
        lines.extend(["", "### Hard-suite first-look refusals (pooled)", ""])
        lines.append("| cause | detail | first | final |")
        lines.append("|---|---|---:|---:|")
        for cause, detail in sorted(
            keys,
            key=lambda key: (-(hard_grouped["first"].get(key, 0) + hard_grouped["final"].get(key, 0)), key),
        )[:30]:
            lines.append(
                f"| {cause} | {detail.replace('|', '/')} | "
                f"{hard_grouped['first'].get((cause, detail), 0)} | "
                f"{hard_grouped['final'].get((cause, detail), 0)} |"
            )
    return "\n".join(lines) + "\n"


def cmd_run(args):
    logs = args.log or [str(path) for path in DEFAULT_LOGS]
    hard_logs = args.hard_log or [str(path) for path in DEFAULT_HARD_LOGS]
    problems = load_humaneval_problems(args.humaneval_data)
    try:
        runner = MontyRunner(workers=args.workers, timeout=args.timeout)
    except ImportError as error:
        raise SystemExit(
            f"pydantic_monty is not importable ({error}); run this step with "
            f"~/opt/monty-venv/bin/python"
        )
    with runner:
        report = build_report(
            logs,
            hard_logs,
            problems,
            args.tasks_dir,
            runner,
            timeout=args.timeout,
        )
    markdown = render_markdown(report)
    if args.out:
        pathlib.Path(args.out).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    if args.markdown:
        pathlib.Path(args.markdown).write_text(markdown, encoding="utf-8")
    if not args.out and not args.markdown:
        sys.stdout.write(markdown)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="score the EXP-005 python programs under CPython and Monty")
    run.add_argument("--log", action="append", help="HumanEval log (repeatable)")
    run.add_argument("--hard-log", action="append", help="run-suite python log (repeatable)")
    run.add_argument("--out", help="write the JSON report")
    run.add_argument("--markdown", help="write the markdown report")
    run.add_argument("--workers", type=int, default=2, help="Monty worker processes (default 2)")
    run.add_argument("--timeout", type=float, default=10, help="per-program limit in seconds")
    run.add_argument("--tasks-dir", default=str(HARD_TASKS))
    run.add_argument("--humaneval-data", default=str(HE_DATA))
    run.set_defaults(func=cmd_run)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
