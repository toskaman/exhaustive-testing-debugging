#!/usr/bin/env python3
"""Validate that a final task report contains mandatory evidence sections.

Mandatory (profile ``full``): commands actually run (with a fenced block),
exit codes, Red/Green proof, mutation-testing status, static-check status,
changed-files list, and an explicit not-tested / residual-risk section.
Profile ``minimal`` requires only commands, exit codes, changed files, and
the not-tested section; the other checks become warnings.

Matching is accent- and case-insensitive and accepts French or English
headings. A section counts as documented when its status is explicit,
including an honest "not run" with the reason named nearby.

Usage:
    python check_evidence_gate.py REPORT.md [--json] [--profile full|minimal]
    python check_evidence_gate.py -            # read report from stdin

Exit codes: 0 = gate passes, 1 = mandatory section(s) missing, 2 = error.
Standard library only. Python 3.9+.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata

STATUS_TOKENS = (
    "ok", "pass", "reussi", "tue", "killed", "killed mutants",
    "survivant", "survivor", "survivors", "non execute", "not run",
    "absent", "n/a", "manuelle", "manual", "execute", "run:",
    "clean", "zero", "aucun",
)
MUTATION_TOKENS = (
    "mutation", "mutmut", "stryker", "cargo-mutants", "cargo mutants",
    "mull", "pitest", "mutant",
)
STATIC_TOKENS = (
    "clippy", "mypy", "ruff", "pyright", "eslint", "tsc --noEmit",
    "analyse statique", "static check", "static analysis", "lint",
    "clang-tidy", "cppcheck", "dotnet format", "analyzers",
    "cargo audit", "pip-audit", "bandit", "semgrep",
)
FILE_EXT_PATTERN = r"\.(py|rs|ts|tsx|js|jsx|cs|cpp|cc|c|h|hpp|go|java|rb|php|md|toml|yaml|yml)\b"


def normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return stripped.lower().replace("\u2019", "'").replace("\u2018", "'")


def _has_status(norm: str, start: int = 0, window: int = 600) -> bool:
    segment = norm[start:start + window]
    for token in STATUS_TOKENS:
        if re.fullmatch(r"[a-z ]+", token) and len(token) <= 5:
            if re.search(r"(?<![a-z])" + re.escape(token) + r"(?![a-z])",
                         segment):
                return True
        elif token in segment:
            return True
    return False


def _first_index(norm: str, tokens) -> int:
    found = [norm.find(t) for t in tokens]
    found = [i for i in found if i >= 0]
    return min(found) if found else -1


def check_report(text: str, profile: str = "full") -> list[dict]:
    norm = normalize(text)
    full = profile == "full"
    results = []

    def add(check_id, label, ok, mandatory, detail=""):
        results.append({
            "id": check_id, "label": label,
            "status": "pass" if ok else ("fail" if mandatory else "warn"),
            "mandatory": mandatory, "detail": detail,
        })

    # 1. Commands run, with at least one fenced code block.
    cmd_idx = _first_index(norm, (
        "commandes executees", "commands run", "commandes lancees",
        "commandes:", "commands executed"))
    fenced = re.findall(r"```[^\n]*\n(.+?)```", text, flags=re.DOTALL)
    has_fence = any(f.strip() for f in fenced)
    add("commands_run",
        "Commandes effectivement exécutées (bloc fenced)",
        cmd_idx >= 0 and has_fence, True,
        "section + bloc de code requis" if not (cmd_idx >= 0 and has_fence)
        else "")

    # 2. Exit codes next to the commands evidence.
    exit_token = _first_index(norm, (
        "code de sortie", "exit code", "exit:", "exit =", "exit="))
    digit_near = bool(
        exit_token >= 0 and re.search(r"\d", norm[exit_token:exit_token + 200]))
    add("exit_codes", "Codes de sortie explicites", digit_near, True,
        "mentionner exit code / code de sortie suivi du nombre réel")

    # 3. Red before / Green after proof (bugfix evidence).
    red_tokens = ("rouge", "avant correctif", "before fix", "red:")
    green_tokens = ("vert", "apres correctif", "after fix", "green:")
    if _first_index(norm, ("non applicable", "not applicable")) >= 0 and \
            _first_index(norm, ("rouge", "red", "bugfix", "correctif")) >= 0:
        red_green = True
    else:
        red_green = (_first_index(norm, red_tokens) >= 0
                     and _first_index(norm, green_tokens) >= 0)
    add("red_green_proof",
        "Preuve Rouge (avant) puis Vert (après correctif)",
        red_green, full,
        "test de non-régression qui échoue avant et passe après")

    # 4. Mutation testing status documented (run or honestly not run).
    # Any occurrence counts: the tool may be named in the commands block
    # and its result documented later in a dedicated section.
    def _documented(tokens) -> bool:
        for token in tokens:
            start = 0
            while True:
                idx = norm.find(token, start)
                if idx < 0:
                    break
                if _has_status(norm, idx):
                    return True
                start = idx + len(token)
        return False

    add("mutation_status", "Statut mutation testing",
        _documented(MUTATION_TOKENS), full,
        "outil + résultat, ou explicitement non exécuté avec raison")

    # 5. Static check status documented.
    add("static_status", "Statut vérifications statiques",
        _documented(STATIC_TOKENS), full,
        "types/lint/SAST + résultat, ou explicitement non exécuté")

    # 6. Changed files listed with plausible paths.
    files_idx = _first_index(norm, (
        "fichiers modifies", "changed files", "fichiers changes",
        "perimetre du diff", "diff scope"))
    has_path = bool(re.search(r"[\w./\\-]{2,}" + FILE_EXT_PATTERN, text))
    add("changed_files", "Liste des fichiers modifiés",
        files_idx >= 0 and has_path, True,
        "section fichiers modifiés + chemins réels")

    # 7. Explicit not-tested / residual-risk section.
    nt_idx = _first_index(norm, (
        "non teste", "not tested", "zones non testees",
        "limites d'environnement", "angles morts", "blind spots"))
    residual = _first_index(norm, (
        "risque residuel", "residual risk", "limites", "angle mort",
        "blind spot", "non couvert"))
    add("not_tested_section",
        "Section explicite Non testé / Limites / Risques résiduels",
        nt_idx >= 0 and residual >= 0, True,
        "nommer ce qui n'a pas été testé et pourquoi")
    return results


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate mandatory evidence sections in a final report.")
    parser.add_argument("report", metavar="PATH",
                        help="report file to check, or - for stdin")
    parser.add_argument("--profile", default="full",
                        choices=["full", "minimal"],
                        help="full: all checks mandatory (default); "
                             "minimal: red/green, mutation and static "
                             "statuses are warnings only")
    parser.add_argument("--json", action="store_true",
                        help="machine-readable JSON output")
    args = parser.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass
    try:
        if args.report == "-":
            text = sys.stdin.read()
        else:
            with open(args.report, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
    except OSError as exc:
        print(f"ERROR: cannot read report: {exc}", file=sys.stderr)
        return 2
    results = check_report(text, profile=args.profile)
    failed = [r for r in results if r["status"] == "fail"]
    verdict = "FAIL" if failed else "PASS"
    if args.json:
        print(json.dumps({
            "verdict": verdict, "profile": args.profile,
            "checks": results,
            "failed": [r["id"] for r in failed],
        }, ensure_ascii=False, indent=2))
    else:
        print(f"check_evidence_gate: {verdict} (profile={args.profile})")
        for r in results:
            mark = {"pass": "OK ", "warn": "WARN", "fail": "FAIL"}[r["status"]]
            suffix = f" -- {r['detail']}" if r["detail"] and r["status"] != "pass" else ""
            print(f"[{mark}] {r['id']}: {r['label']}{suffix}")
        if failed:
            print("Missing mandatory evidence: "
                  + ", ".join(r["id"] for r in failed)
                  + ". Do not claim completion until fixed or moved to "
                    "the not-tested section with a reason.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
