#!/usr/bin/env python3
"""Check prefix -> surface -> prefix round-trips on the golden programs.

Usage:
  python3 roundtrip.py [--limit N]

For every tests/aph/*.aph that has no .diag file and that `aleph check --json`
reports clean, this prints the surface form with `surface.py to-surface`, turns
it back with `to-prefix`, and compares the result with `aleph fmt` byte for
byte. Standard library only.
"""
import argparse
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import surface  # noqa: E402

GOLDEN = REPO_ROOT / "tests" / "aph"


def clean_files(aleph, root=GOLDEN):
    files = []
    for path in sorted(root.glob("*.aph")):
        if path.with_suffix(".diag").exists():
            continue
        result = subprocess.run(
            [aleph, "check", str(path), "--json"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode == 0:
            files.append(path)
    return files


def first_difference(left, right):
    left_lines = left.splitlines()
    right_lines = right.splitlines()
    for lineno in range(1, max(len(left_lines), len(right_lines)) + 1):
        left_text = left_lines[lineno - 1] if lineno <= len(left_lines) else "<missing>"
        right_text = (
            right_lines[lineno - 1] if lineno <= len(right_lines) else "<missing>"
        )
        if left_text != right_text:
            return lineno, left_text, right_text
    return None


def roundtrip_file(path, aleph):
    source = path.read_text(encoding="utf-8")
    tree = surface.load_ast(str(path), aleph)
    surface_text = surface.to_surface(source, tree)
    prefix = surface.convert(surface_text)
    formatted = subprocess.run(
        [aleph, "fmt", str(path)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if formatted.returncode != 0:
        raise RuntimeError((formatted.stderr or formatted.stdout).strip())
    expected = formatted.stdout
    if prefix == expected:
        return None
    difference = first_difference(prefix, expected)
    if difference is None:
        return "outputs differ but no line differs"
    lineno, got, wanted = difference
    return "line %d: got %r, expected %r" % (lineno, got, wanted)


def run(limit=None, aleph=None, root=GOLDEN):
    binary = surface.aleph_binary(aleph)
    files = clean_files(binary, root)
    if limit is not None:
        files = files[:limit]
    failures = []
    for path in files:
        try:
            failure = roundtrip_file(path, binary)
        except Exception as error:  # report the file, keep checking the rest
            failure = "error: %s" % error
        if failure is not None:
            failures.append((path, failure))
    return {
        "total": len(files),
        "ok": len(files) - len(failures),
        "failures": failures,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args(argv)
    result = run(limit=args.limit)
    print("total: %d" % result["total"])
    print("round-trip ok: %d" % result["ok"])
    print("failures: %d" % len(result["failures"]))
    for path, failure in result["failures"]:
        print("%s: %s" % (path.name, failure))
    return 0 if not result["failures"] else 1


if __name__ == "__main__":
    sys.exit(main())
