#!/usr/bin/env python3
"""Audit a git diff for test-cheating patterns.

Detects, in changed test files: tests skipped or focused (``.skip``,
``pytest.mark.skip``, ``#[ignore]``...), test functions removed, net
assertion loss, weak added assertions (``is not None``, ``toBeDefined``...),
empty ``except``/``catch`` blocks, relaxed tolerances or timeouts, and
snapshot updates. Heuristic by design: every finding is a signal to review,
never a proof of intent.

Usage:
    python audit_test_diff.py                 # git diff HEAD (worktree)
    python audit_test_diff.py --staged        # git diff --cached
    python audit_test_diff.py --base origin/main --head HEAD
    python audit_test_diff.py --diff-file change.patch [--json]
    python audit_test_diff.py --diff-file -   # read diff from stdin

Exit codes: 0 = no finding at/above --fail-on, 1 = findings, 2 = error.
Standard library only. Python 3.9+.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys

SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3}

TEST_GLOBS = [
    "test_*.py", "*_test.py", "test_*.rs", "*_test.go", "*_test.c",
    "*_test.cpp", "*_test.cc", "*.test.*", "*.spec.*", "*Test.java",
    "*Tests.cs", "*Test.cs", "*_spec.rb", "*_test.rb", "*.e2e.*",
]
TEST_DIR_MARKERS = ("tests/", "test/", "__tests__/", "spec/", "e2e/")

SKIP_PATTERNS = [
    r"\.skip\s*\(", r"\.only\s*\(", r"pytest\.mark\.(skip|xfail)",
    r"pytest\.skip\s*\(", r"unittest\.skip", r"@Skip\b", r"@disabled\b",
    r"#\[ignore\]", r"\[Ignore\]", r"IgnoreAttribute", r"xit\s*\(",
    r"xdescribe\s*\(", r"pending\s*\(", r"@pytest\.mark\.skipif",
    r"test\.todo\s*\(", r"it\.todo\s*\(",
]
WEAK_PATTERNS = [
    r"assert\w*\([^)]*is not None", r"assert[^;\n]*\bis not None\b",
    r"assertIsNotNone\s*\(", r"assertNotNull\s*\(", r"toBeDefined\s*\(",
    r"toBeTruthy\s*\(", r"assertTrue\(\s*True\s*\)",
    r"expect\(\s*true\s*\)", r"assert\w*\([^)]*!=\s*null",
    r"assert\w*\([^)]*!==\s*null", r"assert\w*\([^)]*is not null",
]
SLEEP_PATTERN = r"(time\.sleep|Thread\.sleep|threading\.sleep|sleep\s*\()"
SNAPSHOT_FLAG_PATTERN = (
    r"(--updateSnapshot|updateSnapshot|UPDATE_SNAPSHOTS|"
    r"snapshot-update|--snapshot-update|record\s*=\s*true)"
)
ASSERT_PATTERN = (
    r"(\bassert\b|\bexpect\s*\(|Assert\.|REQUIRE\s*\(|CHECK\s*\("
    r"|verify\s*\(|assertThat\s*\(|should\s*\.\s*equal)"
)
TEST_FUNC_PATTERN = (
    r"(^\s*def\s+test_|^\s*(it|test)\s*\(|^\s*fn\s+test_|"
    r"^\s*\[Fact\]|^\s*\[Test\]|^\s*func\s+Test|^\s*@test\b)"
)
EMPTY_CATCH_PATTERN = r"\b(except|catch)\b"
EMPTY_BODY_PATTERN = r"^\s*(pass|continue|\.\.\.|}\s*;?\s*|//\s*no-?op)\s*$"
TOLERANCE_PATTERN = (
    r"(rel|abs|eps|epsilon|tolerance|atol|rtol)\s*=\s*"
    r"([0-9]*\.?[0-9]+(?:[eE][+-]?\d+)?)"
)
TIMEOUT_PATTERN = r"(timeout|deadline)\s*=\s*([0-9]+)"


def is_test_file(path: str) -> bool:
    normalized = path.replace("\\", "/")
    lowered = normalized.lower()
    if any(marker in lowered for marker in TEST_DIR_MARKERS):
        return True
    name = lowered.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatch(name, glob.lower()) for glob in TEST_GLOBS)


def parse_diff(text: str) -> dict[str, dict]:
    files: dict[str, dict] = {}
    current = None
    for raw in text.splitlines():
        if raw.startswith("diff --git "):
            parts = raw.split()
            path_b = parts[-1][2:] if len(parts) >= 2 and parts[-1].startswith("b/") else "unknown"
            current = path_b
            files.setdefault(current, {"added": [], "removed": []})
        elif raw.startswith("+++ ") and current is not None:
            target = raw[4:].strip()
            if target.startswith("b/"):
                target = target[2:]
            if target != "/dev/null" and target != current:
                files.setdefault(target, {"added": [], "removed": []})
                current = target
        elif current is None:
            continue
        elif raw.startswith("+") and not raw.startswith("+++"):
            files[current]["added"].append(raw[1:])
        elif raw.startswith("-") and not raw.startswith("---"):
            files[current]["removed"].append(raw[1:])
    return files


def _finding(path, rule, severity, detail, evidence=""):
    return {
        "file": path,
        "rule": rule,
        "severity": severity,
        "detail": detail,
        "evidence": evidence.strip()[:200],
    }


def audit(files: dict[str, dict], all_files: bool = False) -> list[dict]:
    findings: list[dict] = []
    for path, data in sorted(files.items()):
        added, removed = data["added"], data["removed"]
        if not added and not removed:
            continue
        test_file = all_files or is_test_file(path)
        if not test_file:
            continue
        for line in added:
            for pattern in SKIP_PATTERNS:
                if re.search(pattern, line):
                    findings.append(_finding(
                        path, "SKIP_OR_FOCUS_ADDED", "high",
                        "Test skipped/focused: a green suite that does not "
                        "run is not evidence. Justify or remove.", line))
                    break
            for pattern in WEAK_PATTERNS:
                if re.search(pattern, line):
                    findings.append(_finding(
                        path, "WEAK_ASSERTION_ADDED", "medium",
                        "Weak assertion candidate (existence/truthiness "
                        "only). Assert the expected value or invariant.",
                        line))
                    break
            if re.search(SLEEP_PATTERN, line):
                findings.append(_finding(
                    path, "SLEEP_ADDED_IN_TEST", "low",
                    "Sleep in test: masks races/flakiness instead of "
                    "synchronizing on observable state.", line))
            if re.search(SNAPSHOT_FLAG_PATTERN, line):
                findings.append(_finding(
                    path, "SNAPSHOT_UPDATE_FLAG", "medium",
                    "Snapshot auto-update flag added. Review every snapshot "
                    "change by eye; never regenerate blind.", line))
        # Empty except/catch: header line + pass/continue/brace within 3 lines.
        for i, line in enumerate(added):
            if re.search(EMPTY_CATCH_PATTERN, line):
                window = added[i + 1:i + 4]
                if any(re.match(EMPTY_BODY_PATTERN, w) for w in window):
                    findings.append(_finding(
                        path, "EMPTY_CATCH_ADDED", "high",
                        "Empty exception handler added: failures are being "
                        "swallowed instead of asserted.", line))
        # Snapshot files touched.
        normalized = path.replace("\\", "/")
        if "__snapshots__" in normalized or normalized.endswith(".snap"):
            findings.append(_finding(
                path, "SNAPSHOT_FILE_CHANGED", "medium",
                "Snapshot file changed. Require a human-readable "
                "justification in the report.", added[0] if added else ""))
        # Test functions removed (net loss).
        removed_funcs = [ln for ln in removed if re.search(TEST_FUNC_PATTERN, ln)]
        added_funcs = [ln for ln in added if re.search(TEST_FUNC_PATTERN, ln)]
        if len(removed_funcs) > len(added_funcs):
            findings.append(_finding(
                path, "TEST_FUNCTION_REMOVED", "high",
                f"{len(removed_funcs)} test function(s) removed vs "
                f"{len(added_funcs)} added.", removed_funcs[0]))
        # Net assertion loss.
        removed_asserts = [ln for ln in removed if re.search(ASSERT_PATTERN, ln)]
        added_asserts = [ln for ln in added if re.search(ASSERT_PATTERN, ln)]
        if len(removed_asserts) > len(added_asserts):
            findings.append(_finding(
                path, "ASSERTIONS_REMOVED_NET", "high",
                f"{len(removed_asserts)} assertion(s) removed vs "
                f"{len(added_asserts)} added.", removed_asserts[0]))
        # Relaxed tolerance / timeout (numeric increase removed -> added).
        for rule, regex, label in (
            ("TOLERANCE_RELAXED", TOLERANCE_PATTERN, "tolerance"),
            ("TIMEOUT_INCREASED", TIMEOUT_PATTERN, "timeout"),
        ):
            removed_vals = [float(m.group(2)) for ln in removed
                            for m in [re.search(regex, ln)] if m]
            added_vals = [float(m.group(2)) for ln in added
                          for m in [re.search(regex, ln)] if m]
            if removed_vals and added_vals and max(added_vals) > max(removed_vals):
                findings.append(_finding(
                    path, rule, "medium",
                    f"{label} increased {max(removed_vals)} -> "
                    f"{max(added_vals)}: the bar moved to pass. Justify "
                    "with evidence (measured timing/variance).",
                    next((ln for ln in added if re.search(regex, ln)), "")))
    return findings


def get_diff(args) -> str:
    if args.diff_file:
        if args.diff_file == "-":
            return sys.stdin.read()
        with open(args.diff_file, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    if args.staged:
        cmd = ["git", "diff", "--cached"]
    elif args.base:
        cmd = ["git", "diff", args.base, args.head or "HEAD"]
    else:
        cmd = ["git", "diff", "HEAD"]
    proc = subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(
            f"{' '.join(cmd)} failed (exit {proc.returncode}): "
            f"{proc.stderr.strip()}")
    return proc.stdout


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit a git diff for test-cheating patterns.")
    parser.add_argument("--staged", action="store_true",
                        help="audit the staged diff (git diff --cached)")
    parser.add_argument("--base", help="base revision for git diff <base> <head>")
    parser.add_argument("--head", help="head revision (default HEAD)")
    parser.add_argument("--diff-file", metavar="PATH",
                        help="read a unified diff from PATH, or - for stdin")
    parser.add_argument("--all-files", action="store_true",
                        help="scan all changed files, not only test files")
    parser.add_argument("--fail-on", default="medium",
                        choices=["low", "medium", "high", "never"],
                        help="minimum severity that fails (default medium)")
    parser.add_argument("--json", action="store_true",
                        help="machine-readable JSON output")
    args = parser.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass
    try:
        diff_text = get_diff(args)
    except (OSError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    files = parse_diff(diff_text)
    findings = audit(files, all_files=args.all_files)
    threshold = SEVERITY_RANK.get(args.fail_on, 99)
    failing = [f for f in findings
               if SEVERITY_RANK[f["severity"]] >= threshold]
    summary = {sev: sum(1 for f in findings if f["severity"] == sev)
               for sev in ("high", "medium", "low")}
    verdict = "FAIL" if failing else "PASS"
    if args.json:
        print(json.dumps({
            "verdict": verdict,
            "fail_on": args.fail_on,
            "files_in_diff": sorted(files),
            "summary": summary,
            "findings": findings,
        }, ensure_ascii=False, indent=2))
    else:
        print(f"audit_test_diff: {verdict} "
              f"(high={summary['high']} medium={summary['medium']} "
              f"low={summary['low']}, fail-on={args.fail_on})")
        for f in findings:
            print(f"[{f['severity'].upper()}] {f['rule']} {f['file']}")
            print(f"    {f['detail']}")
            if f["evidence"]:
                print(f"    evidence: {f['evidence']}")
        if not findings:
            print("No test-cheating pattern detected in the diff.")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
