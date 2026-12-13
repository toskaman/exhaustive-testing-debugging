# Stack Playbooks — commandes concrètes par écosystème

Chaque section donne la gate minimale exigible sur le périmètre touché, dans l'ordre statique → tests ciblés → mutation diff → suite complète. Adapte la syntaxe au gestionnaire de paquets réel du projet ; ne remplace jamais une commande par une affirmation.

## 1. Natif — Rust

```shell
cargo clippy --all-targets -- -D warnings            # statique bloquant
cargo fmt --check                                    # format (si le projet l'impose)
cargo nextest run <filtre-du-périmètre>               # tests ciblés rapides
cargo test                                            # suite complète
cargo miri test <test>                                # UB mémoire détectés (lent, pas de FFI opaque)
cargo mutants --package <pkg> --timeout 60            # mutation (compléter selon la config du projet)
cargo audit                                           # CVE dépendances
```

- **Property-based** : `proptest` (stratégies, seeds consignés, régression persistée en fichier).
- **Fuzzing** : cible `cargo-fuzz` (libFuzzer) sur les parseurs ; corpus versionné, crash minimisé en régression.
- **Sanitizers** (nightly) : `RUSTFLAGS="-Zsanitizer=address" cargo +nightly test --target <cible>` ; variantes `memory`, `thread`. ASan reste le défaut pour le natif lié.
- **Valgrind** en appoint sur les binaires C interopérés (`valgrind --tool=memcheck`, puis `helgrind`/`drd` pour les races) ; Miri couvre le Rust pur, Valgrind couvre le C ABI.
- Note : Miri ne prouve rien sur le code FFI non instrumenté — le déclarer en « Non testé » si le périmètre touche du C.

## 2. Natif — C / C++

```shell
clang-tidy -p build/ --warnings-as-errors='*'         # statique (après génération du compile_commands.json)
cppcheck --enable=all --error-exitcode=1 src/         # second avis statique
cmake --build build                                   # puis suite via ctest
ctest --test-dir build --output-on-failure -R <périmètre>
ctest --test-dir build --output-on-failure            # suite complète (gate finale)
```

- **Sanitizers** (binaire dédié, jamais mélangé au binaire de prod) :

```shell
cmake -B build-asan -DCMAKE_CXX_FLAGS="-fsanitize=address,undefined -fno-sanitize-recover=all"
cmake --build build-asan && ctest --test-dir build-asan --output-on-failure
# TSan (races) : -fsanitize=thread   |   MSan (clang, mémoire non initialisée) : -fsanitize=memory
```

- **Valgrind** : `valgrind --tool=memcheck --leak-check=full --error-exitcode=99 ./build/<binaire> <args>` ; races : `--tool=helgrind` ou `drd`.
- **Fuzzing** : libFuzzer (`-fsanitize=fuzzer,address`) ou AFL++ sur les parseurs, corpus + dictionnaire du format.
- **Mutation** : Mull (`mull-runner` sur le diff/sélection) ; à défaut, mutations manuelles consignées (borne, signe, opérateur).
- **Fuites** : ASan LeakSanitizer actif par défaut avec ASan ; compteurs FD/RAM stables sur boucle représentative consignés dans le rapport.

## 3. Backend — Python

```shell
ruff check . && ruff format --check .                 # lint + format
mypy --strict <package>                               # ou pyright selon le projet (strict)
pytest <tests-du-périmètre> -x -q                     # ciblés d'abord
pytest -q --cov=<package>                             # suite complète + couverture
bandit -r <package> -ll                               # SAST léger
pip-audit                                             # CVE (ou uv/pip-tools équivalent du projet)
mutmut run --paths-to-mutate <fichiers-du-diff>       # mutation sur le diff (adapter à la version mutmut)
```

- **Property-based** : `hypothesis` avec `@given`, `derandomize` en CI ou seed explicite consigné, `max_examples` et `deadline` choisis (pas de deadline surprise qui skip en silence).
- **Temps** : horloge injectée plutôt que `freezegun` global ; si `freezegun` est utilisé, documenter les interactions (threads, timers) non couvertes.
- **Intégration** : DB/FS réels ou `tmp_path` par test ; interdire le mock de la frontière testée (voir `anti-cheating-and-oracle.md` §5).
- **Fuzzing** : `atheris` (libFuzzer Python) sur les parseurs, ou génération hypothesis hostile (§2.7 matrice) enregistrée en corpus.

## 4. Backend / Web — Node / TypeScript

```shell
npx tsc --noEmit                                      # types stricts (config du projet)
npx eslint . --max-warnings=0                         # lint bloquant si le projet l'exige
npx vitest run <fichiers-du-périmètre>                 # ou jest : npx jest <filtre>
npx vitest run --coverage                              # suite complète + couverture
npm audit --audit-level=high                           # CVE (adapter pnpm/yarn/bun)
npx stryker run --incremental                          # mutation incrémentale sur le diff
```

- **Property-based** : `fast-check` (`fc.assert`, seed consigné, `numRuns` explicite) sur les transformations pures et les parseurs.
- **E2E / traces** : Playwright avec trace systématique en échec :

```shell
npx playwright test <périmètre> --trace on-failure
npx playwright show-trace test-results/<run>/trace.zip   # inspecter DOM, réseau, console avant de conclure
```

Un E2E « vert » sans trace inspectée sur au moins le parcours touché est une preuve incomplète : la trace est la sortie runtime réelle.

- **Déterminisme** : seeds des propriétés consignés, `fake timers` seulement avec horloge injectée comprise, pas de `sleep` de synchronisation (attendre une condition observable).

## 5. Backend — C# / .NET

```shell
dotnet format --verify-no-changes
dotnet build -warnaserror
dotnet test <projet> --filter "<périmètre>"            # ciblés d'abord
dotnet test                                            # suite complète (xUnit/NUnit/MSTest selon projet)
dotnet list <projet> package --vulnerable --include-transitive
npx stryker run --incremental                          # Stryker.NET : adapter la config (fichiers mutants)
```

- **Analyseurs** : `EnableNETAnalyzers` + `AnalysisLevel=latest-recommended` (ou `all`), warnings en erreurs sur le périmètre.
- **Property-based** : `FsCheck` sur les invariants de domaine.
- **Concurrence** : tests de stress répétés ; attention aux `Task.Delay` utilisés comme synchronisation (symptôme de race masquée).
- **Différentiel** : comparer l'ancienne et la nouvelle implémentation sur corpus versionné, octets exacts si le format l'exige.

## 6. Backend — Go (appoint)

```shell
go vet ./...
go test ./<paquet-du-périmètre>/ -run <Test> -count=1
go test -race ./... -count=1                           # détecteur de races (gate concurrence)
go test ./... -count=1                                 # suite complète
go test -fuzz=Fuzz<Nom> -fuzztime=60s ./<paquet>      # fuzzing natif sur les parseurs
govulncheck ./...                                      # CVE stdlib + modules
```

## 7. Sécurité, concurrence & résilience (transversal)

- **SAST** : Semgrep (règles du langage + règles sécurité) ou CodeQL selon le projet ; findings sur le diff = bloquants sauf faux positif démontré.
- **Secrets** : scan de l'historique du diff (gitleaks/trufflehog ou équivalent) avant push.
- **Dépendances** : audits par écosystème ci-dessus ; une CVE critique introduite par le diff bloque la gate.
- **Tests différentiels** : ancien vs nouveau sur corpus représentatif et cas limites de la matrice ; sortie binaire comparée par `cmp`/hash quand le contrat est bit-exact, et le harness lui-même prouvé (corrompre l'oracle, vérifier que le test échoue).
- **Injection de fautes** :

| Panne | Méthode reproductible |
| --- | --- |
| Disque plein | Petit tmpfs / quota / device full monté sur le répertoire de sortie |
| Réseau coupé/lent | Namespace virtuel, proxy toxique (Toxiproxy), `tc netem` sur Linux |
| Crash pendant écriture | `kill -9` à des points d'instrumentation connus, rejeu au redémarrage |
| Timeout aval | Serveur factice qui ne répond jamais / répond en goutte-à-goutte |
| DB indisponible | Instance arrêtée ou permissions révoquées pendant le test |

- **Déterminisme semé** : tout test aléatoire, fuzz ou stress enregistre son seed ; un échec non rejouable faute de seed est un échec de preuve.
- **Horloges fausses** : préférer l'injection d'une horloge au mock global du temps ; documenter ce que la fausse horloge ne couvre pas (vrai scheduling, vrais timers OS).

## 8. Règle de repli universelle

Si un outil de la gate est absent de l'environnement (mutation, fuzzing, sanitizer) : exécute le repli manuel décrit dans `anti-cheating-and-oracle.md` §3 et `systematic-debugging.md`, consigne l'absence exacte dans « Non testé » du rapport, et n'affirme jamais le résultat de l'outil absent.
