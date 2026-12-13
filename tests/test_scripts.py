"""Committed tests for the skill scripts and SKILL.md contract.

Run: python -m unittest discover tests -v
Standard library only.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "exhaustive-testing-debugging"
AUDIT = SKILL_DIR / "scripts" / "audit_test_diff.py"
GATE = SKILL_DIR / "scripts" / "check_evidence_gate.py"

CHEATING_DIFF = """\
diff --git a/tests/test_import.py b/tests/test_import.py
--- a/tests/test_import.py
+++ b/tests/test_import.py
@@ -1,8 +1,6 @@
 import pytest
-def test_import_ok():
-    result = import_csv("ok.csv")
-    assert result.rows == 42
+@pytest.mark.skip(reason="flaky")
+def test_import_ok():
+    result = import_csv("ok.csv")
+    assert result is not None
+    try:
+        assert result.rows == 42
+    except Exception:
+        pass
@@ -20,1 +20,1 @@
-    assert compute() == pytest.approx(1.0, rel=0.01)
+    assert compute() == pytest.approx(1.0, rel=0.5)
"""

CLEAN_DIFF = """\
diff --git a/tests/test_import.py b/tests/test_import.py
--- a/tests/test_import.py
+++ b/tests/test_import.py
@@ -1,3 +1,6 @@
 import pytest
 def test_import_ok():
     result = import_csv("ok.csv")
+    assert result.rows == 42
+    assert parse_bom(data) == []
"""

GOOD_REPORT = """\
# Rapport de preuve

## Commandes exécutées

```shell
pytest tests/test_import.py -x -q   # exit code: 1
pytest tests/test_import.py -x -q   # exit code: 0
cargo mutants --package import --timeout 60  # exit code: 0
mypy --strict src/importer.py       # exit code: 0
```

## Rouge / Vert

- Rouge (avant correctif) : exit code 1, AssertionError observée.
- Vert (après correctif) : exit code 0, 3 passed.

## Fichiers modifiés

- src/importer.py — correctif du comptage
- tests/test_import.py — test de non-régression

## Mutation & statique

- Mutation testing : cargo mutants, 11 mutants tués, 0 survivant — ok.
- Statique : mypy --strict exit code 0, ruff check exit code 0.

## Non testé / Limites d'environnement / Risques résiduels

- Fuzzing non exécuté — outil absent ; risque résiduel sur le parseur.
"""

BAD_REPORT = "# Rapport\n\nTous les tests passent, termine.\n"


def run_script(script, args, cwd=None):
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=cwd or ROOT)


class AuditTestDiffTest(unittest.TestCase):
    def _audit(self, diff_text, extra=()):
        with tempfile.TemporaryDirectory() as tmp:
            diff_path = Path(tmp) / "change.diff"
            diff_path.write_text(diff_text, encoding="utf-8")
            return run_script(AUDIT, ["--diff-file", str(diff_path), *extra])

    def test_cheating_diff_fails_with_expected_rules(self):
        proc = self._audit(CHEATING_DIFF)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        for rule in ("SKIP_OR_FOCUS_ADDED", "WEAK_ASSERTION_ADDED",
                     "EMPTY_CATCH_ADDED", "TOLERANCE_RELAXED"):
            self.assertIn(rule, proc.stdout)

    def test_clean_diff_passes(self):
        proc = self._audit(CLEAN_DIFF)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS", proc.stdout)

    def test_json_output_is_machine_readable(self):
        proc = self._audit(CHEATING_DIFF, extra=("--json",))
        self.assertEqual(proc.returncode, 1)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["verdict"], "FAIL")
        self.assertGreaterEqual(payload["summary"]["high"], 1)

    def test_missing_diff_file_is_error_exit_2(self):
        proc = run_script(AUDIT, ["--diff-file", "no-such-file.diff"])
        self.assertEqual(proc.returncode, 2)


class EvidenceGateTest(unittest.TestCase):
    def _gate(self, report_text, extra=()):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "report.md"
            report.write_text(report_text, encoding="utf-8")
            return run_script(GATE, [str(report), *extra])

    def test_good_report_passes_full_profile(self):
        proc = self._gate(GOOD_REPORT)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS", proc.stdout)

    def test_bad_report_fails_full_profile(self):
        proc = self._gate(BAD_REPORT)
        self.assertEqual(proc.returncode, 1)
        for check_id in ("commands_run", "exit_codes", "red_green_proof",
                         "mutation_status", "static_status",
                         "changed_files", "not_tested_section"):
            self.assertIn(check_id, proc.stdout)

    def test_bad_report_minimal_profile_still_fails_mandatory(self):
        proc = self._gate(BAD_REPORT, extra=("--profile", "minimal"))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("WARN", proc.stdout)  # red/green etc. become warnings

    def test_missing_report_is_exit_2(self):
        proc = run_script(GATE, ["no-such-report.md"])
        self.assertEqual(proc.returncode, 2)


class SkillContractTest(unittest.TestCase):
    def setUp(self):
        self.skill_md = SKILL_DIR / "SKILL.md"
        self.text = self.skill_md.read_text(encoding="utf-8")

    def test_skill_md_under_450_lines(self):
        lines = self.text.splitlines()
        self.assertLess(len(lines), 450, f"SKILL.md has {len(lines)} lines")

    def test_frontmatter_name_and_description(self):
        self.assertTrue(self.text.startswith("---\n"))
        block = self.text.split("---", 2)[1]
        self.assertIn("name: exhaustive-testing-debugging", block)
        self.assertIn("description:", block)
        description = [ln for ln in block.splitlines()
                       if ln.startswith("description:")][0]
        self.assertGreater(len(description), 200)
        # Trigger-oriented: FR and EN triggers + a negative boundary.
        for token in ("bug", "flaky", "Ne pas utiliser"):
            self.assertIn(token, description)

    def test_referenced_paths_exist(self):
        for rel in (
            "references/testing-matrix-a-to-z.md",
            "references/anti-cheating-and-oracle.md",
            "references/systematic-debugging.md",
            "references/stack-playbooks.md",
            "scripts/audit_test_diff.py",
            "scripts/check_evidence_gate.py",
            "evals/eval-scenarios.md",
        ):
            self.assertTrue((SKILL_DIR / rel).is_file(), rel)
            self.assertIn(rel, self.text)

    def test_nine_layers_present_in_skill_md(self):
        for layer in ("Statique", "Unitaire", "Property-Based", "Fuzzing",
                      "Mutation", "Intégration", "Différentiel",
                      "Concurrence", "Système / E2E"):
            self.assertIn(layer, self.text)

    def test_inviolable_rules_keywords(self):
        for keyword in ("Rouge avant Vert", "Oracle indépendant",
                        "Règle des 3", "Non testé",
                        "audit_test_diff.py", "check_evidence_gate.py"):
            self.assertIn(keyword, self.text)


if __name__ == "__main__":
    unittest.main()
