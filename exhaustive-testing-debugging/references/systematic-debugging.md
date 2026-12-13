# Systematic Debugging — protocole en 4 phases

Pour tout bug, régression, crash, intermittence et test flaky. Le principe directeur : **observer le runtime réel, former une hypothèse falsifiable, changer un seul facteur, prouver**. Toute édition sans cette chaîne est du shotgun debugging, donc interdite.

## Phase 1 — Reproduire via le runtime réel

Objectif : un symptôme observable, rejouable, minimisé. Aucun correctif avant cette phase terminée.

1. **Capture le symptôme exact** : message, code de sortie, trace, entrée fautive complète. « Ça plante parfois » n'est pas un symptôme.
2. **Inspecte le comportement réel** avant de lire le code suspect : logs structurés de l'exécution fautive, debugger (point d'arrêt sur les données, pas au hasard), profiler si le symptôme est perf, trace d'exécution ou de requêtes. Lis les valeurs réelles des variables clés, pas celles que tu supposes.
3. **Rends la reproduction rejouable** : commande minimale, seed fixé, environnement noté (versions, OS, données). Pour l'intermittent : boucle mesurée (N runs, taux d'échec), stress, seeds variés systématiquement, puis seed fautif conservé.
4. **Minimise** : retire données et étapes jusqu'au plus petit cas qui échoue encore. Chaque suppression qui fait disparaître le bug est une information : note-la, elle pointe vers la cause.
5. **Instrumentation temporaire** si le runtime ne suffit pas : prints/assertions de diagnostic **datés et retirés en Phase 4**. Une instrumentation qu'on oublie est pire qu'aucune.

Sortie de phase : un cas reproductible en une commande, avec le taux d'échec si intermittent. Sans cela, la seule action légitime suivante est plus d'instrumentation.

### Cas flaky

- Un test flaky est un bug du système (produit ou test) non diagnostiqué, jamais une raison de skip.
- Mesure le taux (`for i in {1..50}`, runs répétés en CI), isole les variables (temps, ordre, parallélisme, réseau, état partagé, horloge).
- Causes classiques à éliminer dans l'ordre : dépendance à l'heure réelle, ordre d'exécution ou de complétion, état global/fichier partagé, ports et ressources fixes, aléatoire sans seed, tolérance sur mesure instable.

## Phase 2 — Hypothèse falsifiable et dichotomie

1. **Énonce l'hypothèse avant l'expérience**, par écrit : « Si la cause est X, alors changer X seul doit faire disparaître le symptôme ; si le symptôme persiste, X est réfuté. »
2. **Un seul facteur à la fois.** Toute expérience qui change deux choses est invalide : impossible d'attribuer l'effet.
3. **Dichotomie de code** : coupe le chemin fautif au milieu (log conditionnel, court-circuit, entrée synthétique) et resserre l'intervalle à chaque résultat.
4. **Dichotomie de données** : même entrée minimale qui passe vs qui échoue ; fais varier un champ à la fois jusqu'à la frontière.
5. **Dichotomie temporelle (`git bisect`)** quand une régression est suspectée :

```shell
git bisect start <version-mauvaise> <version-bonne>
# à chaque étape : commande de reproduction, puis
git bisect good   # ou: git bisect bad
git bisect reset
```

6. **Réfutation = progrès.** Note les hypothèses réfutées et les preuves qui les réfutent ; elles font partie du rapport si elles ont coûté cher.

## Phase 3 — Correctif à la cause racine

1. **Test de non-régression d'abord** : il reproduit le bug (Rouge obligatoire sur l'ancien code, pour la bonne raison).
2. **Correctif minimal** sur la cause identifiée en Phase 2, pas sur le symptôme le plus visible. Si le correctif touche un symptôme (« augmenter le buffer »), exige la preuve que la cause est bien la borne.
3. **Vert sur le même test**, même commande. Puis tests ciblés du voisinage.
4. **Compteur d'échecs de correctif** : chaque tentative qui ne supprime pas le symptôme compte pour 1.

### Disjoncteur « Règle des 3 »

Après **3 échecs consécutifs de correctif** :

1. **STOP** toute nouvelle édition spéculative.
2. **Revert** tous les essais non prouvés (reviens au dernier état dont le comportement est connu).
3. **Remets en cause les hypothèses de base** : le symptôme est-il bien celui cru ? La reproduction est-elle fidèle au cas réel ? L'architecture (concurrence, cycle de vie, format d'échange) rend-elle le bug structurel ?
4. **Reformule** le problème avec les preuves accumulées (hypothèses réfutées incluses) et repars en Phase 1 avec cette reformulation, ou escalade avec un dossier factuel.
5. Jamais de 4e essai aléatoire « au cas où ».

### Masquages interdits (rejet automatique)

`sleep` ajouté, retry sans borne ni idempotence, `catch`/`except` vide, check désactivé ou tolérance élargie, timeout gonflé, mock remplaçant le composant fautif, ordre forcé dans un test de concurrence. Chacun transforme un bug connu en bug caché : pire que l'état initial.

## Phase 4 — Verification Gate

1. Rejoue la reproduction minimale : le symptôme a disparu, pour la bonne raison (pas parce que le chemin n'est plus pris — vérifie par un log ou un compteur que le code corrigé est bien exécuté).
2. Tests ciblés, puis suite complète (ou le sous-ensemble justifié le plus large).
3. Si des tests ont changé : `scripts/audit_test_diff.py`, findings corrigés ou justifiés.
4. Mutation ciblée sur le diff (outil ou manuelle, §3 de `anti-cheating-and-oracle.md`).
5. **Nettoie l'instrumentation** de Phase 1 : prints, breakpoints, fichiers temporaires. Vérifie le diff final ligne à ligne sur ce point.
6. Rapport au format de `SKILL.md` §7, passé à `scripts/check_evidence_gate.py`. Le bug est « corrigé » quand le gate passe et que Rouge/Vert sont tous deux consignés.

## 5. Outils d'observation runtime (par besoin)

| Besoin | Outils usuels |
| --- | --- |
| Valeurs intermédiaires | Debugger (gdb/lldb, pdb/debugpy, IDE), logs structurés temporaires |
| Perf / CPU / allocation | Profiler natif (perf, VTune), `py-spy`/cProfile, `--prof` Node, allocations trackées |
| Races mémoire et données | ASan/UBSan/TSan (natif), `-race` (Go), ThreadSanitizer builds |
| Réseau / E2E | Trace Playwright inspectée, HAR, logs proxy, tcpdump/Wireshark si filaire |
| Historique | `git bisect`, `git log -p` ciblé, blame sur les lignes du chemin fautif |

Les commandes exactes par stack sont dans `stack-playbooks.md`.

## 6. Dégradation de contexte en session longue

Signes que la qualité de raisonnement chute (fenêtre saturée, contradictions, boucles) :

- Tu décris deux fois le même comportement de façon incompatible.
- Tu relis les mêmes fichiers sans décision nouvelle.
- Tu « te souviens » d'un résultat de test que plus aucune sortie ne montre.
- Les hypothèses réfutées réapparaissent comme neuves.

Contre-mesures immédiates :

1. **Écris un point de contrôle** avant de continuer : symptôme, reproduction (commande exacte), hypothèses testées et réfutées avec preuves, décisions prises, prochaines expériences ordonnées. Fichier court, lu en tête de la suite.
2. **Repars des preuves écrites**, pas des souvenirs de conversation : relis le point de contrôle et les sorties consignées.
3. Si un sous-agent est disponible : délègue la Phase 1 ou la relecture du diff à un contexte vierge muni du point de contrôle et du contrat.
4. Si la contradiction porte sur un fait runtime : réexécute la commande décisive plutôt que de trancher de mémoire.
5. **Économie de contexte** en continu : sorties filtrées aux échecs et compteurs, commandes exactes conservées pour rejeu, aucun log massif collé en entier.

## 7. Format minimal du journal de débogage

Tiens ce journal au fil de l'eau (une ligne par expérience) ; il alimente directement le rapport final :

```text
<heure ou étape> | hypothèse → expérience (1 facteur) → résultat → conclusion
```
