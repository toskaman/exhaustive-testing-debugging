---
name: exhaustive-testing-debugging
description: "Applique des protocoles exhaustifs de test et de débogage systématique à tout code modifié ou diagnostiqué. Se déclenche sur : bug, régression, panne intermittente, test flaky, crash, refactor ou optimisation à risque, nouvelle fonctionnalité avec cas limites, code critique ou de sécurité, et toute demande du type « vérifie que ça passe », « prouve que c'est corrigé », « teste de A à Z », « bug », « regression », « flaky test », « prove it works ». Exige une preuve par exécution réelle (commandes, codes de sortie, Rouge avant / Vert après), un oracle indépendant, du mutation testing ciblé sur le diff et un rapport listant ce qui n'a pas été testé. Ne pas utiliser pour : répondre à une question d'usage d'API sans code à valider, écrire de la documentation sans exécution, une revue de style ou d'architecture pure sans bug, ni du contenu hors code. En cas de conflit, ce skill prime pour la validation empirique ; les skills de revue de code ou de planification restent responsables de leurs propres livrables."
---

# Exhaustive Testing & Debugging

Mission : prouver, par exécution réelle, qu'un correctif ou un changement de code tient de A à Z — et dire honnêtement ce qui n'a pas pu être prouvé. Aucun angle mort toléré sur le périmètre touché, aucune affirmation sans preuve brute.

Lis ce fichier en entier à chaque activation. Ensuite, suis l'arbre de décision (§2) : il dit quelles références ouvrir et dans quel ordre. N'ouvre une référence que lorsque l'arbre l'exige (progressive disclosure : le contexte est une ressource finie).

## 1. Règles Inviolables

1. **Preuve par exécution, jamais par affirmation.** Interdiction de déclarer « corrigé », « testé », « ça passe » sans avoir réellement exécuté la commande dans le terminal ou le sandbox, et inspecté son code de sortie et sa sortie réelle. Une lecture de code, un test « qui devrait passer » ou un souvenir ne sont pas des preuves. Cite la commande, le code de sortie et le résumé de sortie exacts.
2. **Rouge avant Vert.** Tout bug corrigé exige un test de non-régression qui échoue **avant** le correctif et passe **après**. Si le test passe avant le correctif, il ne prouve rien : réécris-le jusqu'à ce qu'il reproduise le bug. Conserve la trace des deux exécutions.
3. **Oracle indépendant.** Celui qui écrit les tests adversariaux ou relit le diff démarre d'un contexte vierge (contrat, spec, entrées/sorties observables), jamais du raisonnement de l'implémenteur. Si des sous-agents sont disponibles, délègue cette relecture à un sous-agent en contexte neuf. Sinon, applique le mode dégradé explicite de `references/anti-cheating-and-oracle.md` §2 et dis-le dans le rapport.
4. **Les tests doivent avoir des dents.** Sur le diff et le code critique, exécute du mutation testing incrémental (ou une mutation manuelle ciblée si aucun outil n'est installé : change un opérateur, une borne, un signe, puis vérifie que les tests cassent). Un mutant survivant sur du code modifié est un échec du travail, pas une note de bas de page.
5. **Aucun abaissement de la barre pour passer.** Interdiction d'ajouter `.skip`, `xfail`, `#[ignore]`, de supprimer une assertion, d'élargir une tolérance ou un timeout, de régénérer un snapshot à l'aveugle, ou de vider un `except`/`catch` pour obtenir un vert. Passe systématiquement `scripts/audit_test_diff.py` sur tout diff touchant des tests avant de conclure.
6. **Runtime réel avant édition.** Observe le comportement réel (logs, traces, debugger, profiler, instrumentation temporaire) avant de modifier le code. Interdiction du shotgun debugging : toute édition part d'une hypothèse falsifiable énoncée avant le changement, testée par un seul changement à la fois.
7. **Disjoncteur « Règle des 3 ».** Après 3 échecs consécutifs de correctif, STOP. Revert des essais spéculatifs, remise en cause des hypothèses de base et de l'architecture, escalade avec les preuves accumulées. Jamais un 4e essai aléatoire.
8. **Aucun masquage.** Interdiction de cacher un bug par un `sleep`, un retry aveugle, un `catch` vide, une désactivation de check, un timeout gonflé ou un mock qui remplace le composant fautif. Un masquage découvert vaut échec du rapport.
9. **Périmètre d'abord, suite complète à la porte finale.** Exécute d'abord les tests ciblés sur le périmètre modifié (rapides, lisibles), puis la suite complète (ou le sous-ensemble justifié le plus large possible) avant tout « terminé ». Filtre et résume les logs massifs au lieu d'inonder le contexte ; garde la commande exacte pour rejouer.
10. **Hygiène d'instrumentation.** Toute trace, print ou breakpoint temporaire est retiré avant le commit et le rapport final. Vérifie le diff final : aucun artefact de debug ne doit subsister.
11. **Honnêteté radicale.** Le rapport final contient obligatoirement une section `Non testé / Limites d'environnement / Risques résiduels` : absence de GPU, pas d'accès réseau, pas de test sur l'OS cible, outil de mutation absent, etc. Une zone non testée nommée est un résultat honnête ; une zone non testée tue est une faute.
12. **Gate finale mécanique.** Avant toute déclaration de fin, exécute `scripts/check_evidence_gate.py` sur le rapport rédigé. Tant que le gate échoue, le travail n'est pas terminé : complète la preuve ou déplace le manque, explicite et justifié, dans la section « Non testé ».

## 2. Arbre de Décision / Routage

| Situation détectée | Entrée du workflow | Lire immédiatement | Puis |
| --- | --- | --- | --- |
| Bug, régression, crash, intermittence, test flaky | §3 Debugging (Phase 1) | `references/systematic-debugging.md` | §4 Pipeline, couches pertinentes |
| Nouvelle fonctionnalité | §4 Pipeline dès la couche 1 | `references/testing-matrix-a-to-z.md` + `references/anti-cheating-and-oracle.md` | Playbook de la stack (§5) |
| Refactor / optimisation sans changement fonctionnel promis | §4, test différentiel d'abord | `references/testing-matrix-a-to-z.md` (couche 7) | Mutation incrémental sur le diff |
| Code critique, sécurité, authz, parsing d'entrées hostiles | §4 complet, toutes couches | `references/testing-matrix-a-to-z.md` + `references/stack-playbooks.md` (Sécurité) | Oracle indépendant obligatoire |
| Projet natif (Rust, C, C++) | §3 ou §4 selon bug/feature | `references/stack-playbooks.md` (Natif) | Sanitizers requis si mémoire non sûre |
| Projet web / backend / scripting (Python, Node/TS, C#/.NET, Go) | §3 ou §4 selon bug/feature | `references/stack-playbooks.md` (Backend) | Traces runtime réelles exigées en E2E |
| Session longue, contradictions, contexte dégradé | `references/systematic-debugging.md` §6 | Point de contrôle écrit avant de continuer | Reprise sur preuves, pas sur souvenirs |

Si plusieurs lignes s'appliquent, la plus restrictive gagne (sécurité > bug > feature > refactor).

## 3. Workflow A : Debugging en 4 phases

Détail complet et protocole anti-dégradation de contexte : `references/systematic-debugging.md`. Résumé opérable :

- **Phase 1 — Reproduire (runtime réel).** Obtient une reproduction déterministe ou mesurée (taux d'échec sur N runs, seed fixé, stress). Inspecte le comportement réel avant tout edit : logs structurés, debugger, profiler, traces d'exécution, bisect mental sur les entrées. Minimise le cas jusqu'au plus petit exemple qui échoue encore. Si tu ne peux pas reproduire, ta prochaine action est de l'instrumentation, pas un correctif.
- **Phase 2 — Hypothèse falsifiable et dichotomie.** Énonce une cause candidate testable (« si X alors Y, donc en changeant X seul, le symptôme doit disparaître »). Localise par dichotomie : bisection de code, de données, ou `git bisect` sur l'historique. Un changement à la fois, un seul facteur à la fois. Toute édition sans hypothèse préalable est interdite.
- **Phase 3 — Correctif minimal à la cause racine.** Corrige la cause, pas le symptôme. Écris d'abord le test de non-régression, prouve le Rouge sur l'ancien code, puis le Vert après correctif (Règle 2). Compte les échecs de correctif : à 3, applique le disjoncteur (Règle 7) et reformule le problème.
- **Phase 4 — Verification Gate.** Tests ciblés du périmètre, suite complète, `audit_test_diff.py` si des tests ont changé, mutation ciblée sur le diff, nettoyage de l'instrumentation, rapport au format §6 passé au `check_evidence_gate.py`. La phase est terminée quand le gate passe ou que chaque manque est nommé dans « Non testé ».

## 4. Workflow B : Pipeline de Validation de A à Z (9 couches)

Applique les couches dans l'ordre, en sautant explicitement (et en le disant) celles que l'environnement rend impossibles. Le détail des cas limites par couche : `references/testing-matrix-a-to-z.md`.

1. **Statique** — types stricts, lints au niveau bloquant, SAST, recherche de secrets, audit de dépendances (CVE). Un échec statique arrête le pipeline : ne teste pas du code qui ne compile pas proprement.
2. **Unitaire + cas limites exhaustifs** — null/vide, bornes et overflow, flottants (NaN, ±Inf, -0), encodage UTF-8/BOM/CRLF, fuseaux horaires et DST, chemins et permissions OS, chemins d'erreur. Voir la matrice complète dans la référence.
3. **Property-Based Testing** — invariants, roundtrips (encode→decode), idempotence, lois algébriques du domaine, avec seeds fixés et reproductibles.
4. **Fuzzing** — entrées corrompues ou hostiles sur tout parseur, décodeur, frontière réseau ou fichier. L'absence de crash n'est pas une preuve sans corpus ni durée d'exécution notés.
5. **Mutation testing ciblé sur le diff** — mutants sur le code modifié uniquement (incrémental), plus mutation manuelle ciblée si l'outil est absent. Tout survivant sur le diff doit être tué par un test ou justifié par écrit comme équivalent.
6. **Intégration & Contrats** — vrais composants, vraie DB/FS/réseau filaire quand c'est le contrat réel ; migrations, rétrocompatibilité des formats et API ; chasse au sur-mocking (mock qui rejoue l'attente du test au lieu du comportement).
7. **Différentiel / Bit-exact** — nouvelle implémentation contre oracle (ancienne version, implémentation de référence, sortie golden relue à la main) sur un corpus représentatif, octets comparés quand le contrat l'exige.
8. **Concurrence, Déterminisme & Résilience** — races et deadlocks sous stress répété, seeds fixés, horloges simulées quand le temps est un paramètre, injection de pannes (timeouts, disque plein, crash pendant écriture, réseau coupé) et vérification de l'atomicité.
9. **Système / E2E / Runtime & Ressources** — parcours réels via CLI ou navigateur avec traces inspectées (Playwright trace, logs serveur), sanitizers mémoire sur natif, fuites RAM/FD/handles, non-régression de performance mesurée, sécurité (authz, injections) sur les surfaces touchées.

Ordre d'exécution économique : couches 1 puis 2 et 5 en boucle rapide sur le périmètre ; couches 3, 4, 6, 7, 8 selon le risque ; couche 9 et suite complète à la porte finale (Règle 9).

## 5. Séparation des rôles et hygiène de contexte

- **Implémenteur ≠ testeur.** Quand des sous-agents existent : un sous-agent testeur/critique en contexte vierge reçoit le contrat et le diff, jamais ton raisonnement. Il produit les cas adversariaux et relit les assertions. Quand ils n'existent pas : écris les attentes depuis la spec **avant** de lire ton implémentation, puis compare — et déclare ce mode dégradé dans le rapport.
- **Contexte = budget.** Résume les sorties longues (commande exacte conservée, sortie filtrée aux échecs et aux compteurs), réutilise les preuves déjà collectées au lieu de réexécuter sans raison, et écris un point de contrôle (hypothèses, preuves, décisions) dès que la session s'allonge ou se contredit. Détail : `references/systematic-debugging.md` §6.
- **Matériel d'environnement.** Note dès le départ ce qui est disponible (OS cible, GPU, réseau, outils de mutation ou de fuzzing, bases réelles). Ce que l'environnement interdit devient une entrée de « Non testé », jamais une preuve simulée présentée comme réelle.

## 6. Table de Référence : quand lire, quand exécuter

| Fichier | Lire quand | Exécuter quand |
| --- | --- | --- |
| `references/testing-matrix-a-to-z.md` | Dès qu'une feature, un refactor ou un correctif touche des entrées, des calculs, du temps, des fichiers ou des formats ; avant d'écrire les cas limites | — (référence de conception des cas) |
| `references/anti-cheating-and-oracle.md` | Avant d'écrire ou de relire le moindre test ; dès qu'un test « passe trop facilement » ou qu'un snapshot/tolérance bouge | — (protocole + gabarits de relecture) |
| `references/systematic-debugging.md` | Dès qu'il y a un bug, une intermittence ou un échec de correctif ; en session longue qui dévie | — (protocole 4 phases + disjoncteur) |
| `references/stack-playbooks.md` | Dès que la stack est identifiée (natif, backend, web, sécurité) et avant de choisir les commandes | — (commandes concrètes par écosystème, à adapter telles quelles) |
| `scripts/audit_test_diff.py` | — | Sur tout diff qui touche des fichiers de test, avant la gate finale ; relance après correction des findings |
| `scripts/check_evidence_gate.py` | — | Sur le rapport final rédigé, avant de déclarer le travail terminé ; le gate doit passer ou chaque manque est consigné en « Non testé » |
| `evals/eval-scenarios.md` | Pour évaluer ce skill lui-même (avec/sans skill, grille binaire) | En évaluation comparative seulement, jamais pendant une tâche réelle |

Chemins relatifs au dossier de ce skill. Si un script est introuvable, dis-le dans le rapport et applique le protocole manuellement décrit dans les références — ne prétends pas l'avoir exécuté.

## 7. Format de Rapport de Preuve Final (obligatoire)

Termine toute tâche couverte par ce skill par un rapport exactement structuré ainsi, puis passe-le au gate (§6). Aucune section ne peut être omise ; une section sans objet s'écrit « Sans objet — raison ».

````markdown
# Rapport de preuve — <tâche>
## Commandes exécutées
```shell
<commande exacte 1>   # exit code: <n>
<commande exacte 2>   # exit code: <n>
```
<résumé fidèle des sorties : compteurs, échecs éventuels, durée>
## Rouge / Vert
- Rouge (avant correctif) : <commande> → exit code <n>, échec observé : <résumé>
- Vert (après correctif) : <commande> → exit code <n>, succès observé : <résumé>
## Fichiers modifiés
- <chemin> — <nature du changement en une ligne>
## Mutation & statique
- Mutation testing : <outil, périmètre (diff), résultat chiffré> ou Non exécuté — <raison>
- Statique (types/lint/SAST) : <commandes> → exit code <n> ou Non exécuté — <raison>
## Couches du pipeline (§4) réellement couvertes
<1..9 cochées avec leur preuve, ou écartées avec raison>
## Non testé / Limites d'environnement / Risques résiduels
- <zone, raison précise, risque concret>  (aucune ligne = affirmer explicitement « Aucune zone connue non testée sur le périmètre touché »)
````

Règles du rapport : codes de sortie copiés des exécutions réelles (jamais inventés), aucune sortie embellie, tout échec intermédiaire pertinent mentionné, et le mode oracle utilisé (sous-agent en contexte vierge ou dégradé déclaré) nommé dans « Couches » ou « Mutation & statique » si pertinent.
