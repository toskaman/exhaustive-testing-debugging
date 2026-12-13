# exhaustive-testing-debugging

[![CI](https://github.com/toskaman/exhaustive-testing-debugging/actions/workflows/ci.yml/badge.svg)](https://github.com/toskaman/exhaustive-testing-debugging/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-1.0.0-blue.svg)](#)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-green.svg)](https://agentskills.io)
[![Python](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org)

**Un Agent Skill portable (standard ouvert Agent Skills / `SKILL.md`) qui impose la preuve par exécution pour le testing et le debugging de A à Z : 9 couches de validation, protocole de débogage en 4 phases, oracle indépendant, mutation testing sur le diff, et rapport final listant explicitement ce qui n'a pas été testé.**

A portable Agent Skill (open Agent Skills specification) enforcing proof-by-execution for testing and debugging end to end: 9 validation layers, a 4-phase systematic debugging protocol, an independent oracle, diff-scoped mutation testing, and a final evidence report that must list what was *not* tested.

## Pourquoi

Les agents savent écrire du code et des tests. Le mode d'échec dominant n'est pas l'erreur de syntaxe, c'est le vert de complaisance : test skippé, assertion affaiblie à `is not None`, snapshot régénéré à l'aveugle, `sleep` ajouté pour masquer une race, puis « tous les tests passent » sans une seule commande ni un seul code de sortie cité. Ce skill transforme ces écarts en violations détectables, mécaniquement ou par protocole, et exige une preuve Rouge (avant correctif) / Vert (après).

## Les 9 couches de A à Z

1. **Statique** — types stricts, lints bloquants, SAST, secrets, CVE.
2. **Unitaire + cas limites exhaustifs** — null/vide, bornes/overflow, flottants, UTF-8/BOM/CRLF, fuseaux/DST/horloge monotone, chemins/permissions OS, erreurs.
3. **Property-Based Testing** — invariants, roundtrips, idempotence, seeds fixés.
4. **Fuzzing** — entrées corrompues/hostiles sur les parseurs.
5. **Mutation testing ciblé sur le diff** — incrémental, ou manuel si aucun outil n'est installé.
6. **Intégration & Contrats** — vrais DB/FS/réseau, migrations, rétrocompatibilité, anti-sur-mocking.
7. **Différentiel / Bit-exact** — nouvelle implémentation contre oracle, octets comparés.
8. **Concurrence, Déterminisme & Résilience** — races, deadlocks, seeds, fausses horloges, pannes injectées, atomicité.
9. **Système / E2E / Runtime & Ressources** — traces réelles (CLI, Playwright), sanitizers, fuites, non-régression perf, sécurité/authz.

## Structure

```text
exhaustive-testing-debugging/
├── SKILL.md                              # < 450 lignes : règles, routage, workflow, gabarit de rapport
├── references/
│   ├── testing-matrix-a-to-z.md          # 9 couches + matrice complète des cas limites
│   ├── anti-cheating-and-oracle.md       # oracle indépendant, Agentic TDD, assertions faibles, snapshots
│   ├── systematic-debugging.md           # 4 phases, règle des 3, dégradation de contexte
│   └── stack-playbooks.md                # commandes par écosystème (Rust/C/C++, Python, Node/TS, C#/.NET, Go, sécurité)
├── scripts/
│   ├── audit_test_diff.py                # détecte la triche dans un git diff de tests
│   └── check_evidence_gate.py            # valide les sections obligatoires du rapport final
└── evals/
    └── eval-scenarios.md                 # 4 scénarios + near-miss + grille Pass/Fail avec/sans skill
```

`SKILL.md` reste court par progressive disclosure : il route vers les références au moment où elles servent, au lieu de tout charger d'emblée.

## Installation

### Installeurs automatiques (copie vers les dossiers skills locaux)

```powershell
# Windows (PowerShell) — toutes cibles connues, ou cible par cible
.\install.ps1 -Target claude, codex, antigravity
.\install.ps1 -Target all -DryRun
```

```bash
# macOS / Linux
bash install.sh claude codex antigravity
bash install.sh all --dry-run
```

Cibles : `claude` (`~/.claude/skills`), `codex` (`~/.codex/skills`), `agents` (`~/.agents/skills`, générique), `antigravity` (`~/.gemini/skills`), `cursor` (`~/.cursor/skills`), `windsurf` (`~/.windsurf/skills`), `freebuff` (`%APPDATA%/Freebuff/skills` ou `~/Library/Application Support/Freebuff/skills`). Les installeurs n'écrasent que le dossier `exhaustive-testing-debugging` de la cible.

### Par agent

| Agent | Méthode |
| --- | --- |
| Claude Code | `install.ps1 -Target claude`, ou copier `exhaustive-testing-debugging/` dans `~/.claude/skills/` |
| Codex (CLI/IDE) | `install.ps1 -Target codex`, ou copier dans `~/.codex/skills/` |
| Muse | `muse skills install <chemin-du-dossier-clone>` (installeur géré), ou `.agents/skills/exhaustive-testing-debugging` dans un projet |
| Antigravity / Gemini | `install.ps1 -Target antigravity`, ou copier dans `~/.gemini/skills/` ; en projet : `.agents/skills/` |
| Cursor | `install.ps1 -Target cursor`, ou copier dans `~/.cursor/skills/` |
| Windsurf | `install.ps1 -Target windsurf`, ou copier dans `~/.windsurf/skills/` |
| Freebuff | `install.ps1 -Target freebuff` ; à défaut de support natif des skills, `AGENTS.md` à la racine route les agents compatibles vers ce skill |
| Autre agent MCP / IDE agentique | Copier le dossier dans son répertoire de skills s'il suit le standard Agent Skills ; sinon pointer `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` de ce repo vers `exhaustive-testing-debugging/SKILL.md` |

### Vérification post-installation

```shell
# Doit afficher le skill dans la liste des skills de l'agent, p. ex. avec Muse :
muse skills validate exhaustive-testing-debugging --json   # valid: true
```

## Déclenchement et usage

Le skill se déclenche sur le bug, la régression, l'intermittence, le test flaky, le refactor à risque, la feature à cas limites, le code critique/sécurité — en français comme en anglais (« prouve que c'est corrigé », « prove it works », « teste de A à Z »). Il ne se déclenche pas sur une simple question d'usage d'API ou de la documentation sans code à exécuter (scénario near-miss dans `evals/`).

Exemples après installation :

```text
Ce test est flaky depuis hier, trouve la cause et prouve le correctif.
Refactore ce module sans changer le format de sortie, prouve-le par test différentiel.
Vérifie que l'import CSV tient les cas limites d'encodage et de sécurité, de A à Z.
```

## Scripts

```shell
# 1) Auditer un diff qui touche des tests (skips, assertions retirées/affaiblies,
#    except vides, tolérances relâchées, snapshots régénérés…)
python exhaustive-testing-debugging/scripts/audit_test_diff.py --json
python exhaustive-testing-debugging/scripts/audit_test_diff.py --staged
python exhaustive-testing-debugging/scripts/audit_test_diff.py --base origin/main --head HEAD

# 2) Valider le rapport final avant de déclarer le travail terminé
python exhaustive-testing-debugging/scripts/check_evidence_gate.py rapport-final.md
python exhaustive-testing-debugging/scripts/check_evidence_gate.py rapport-final.md --profile minimal
```

Codes de retour : `0` = passe, `1` = findings/sections manquantes, `2` = erreur. Python 3.9+, bibliothèque standard uniquement, aucune dépendance.

## Évaluation

`exhaustive-testing-debugging/evals/eval-scenarios.md` définit 4 scénarios réalistes (concurrence/intermittence, refactor différentiel, feature sécurité/encodage, détection de test faible), 1 scénario near-miss qui ne doit pas déclencher le skill, et une grille binaire Pass/Fail pour comparer le même agent avec et sans le skill.

## Développement

```shell
python -m unittest discover tests -v   # scripts + contrat SKILL.md (lignes < 450, chemins, 9 couches)
python -m compileall exhaustive-testing-debugging/scripts tests
```

La CI GitHub (`.github/workflows/ci.yml`) rejoue cette suite à chaque push et pull request.

## Compatibilité

| Surface | Support |
| --- | --- |
| Standard Agent Skills (`SKILL.md` + références relatives) | Natif : Claude Code, Codex, Muse, Antigravity/Gemini, Cursor, Windsurf |
| Scripts Python autonomes | Tout environnement avec Python 3.9+ et un terminal |
| Agents sans support skills | Repli par fichiers d'instructions racine : `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` |

Validation vérifiée avec `muse skills validate` (profil `agent-skills-common-subset`, `valid: true`, zéro diagnostic).

## Licence

MIT — voir [LICENSE](LICENSE).
