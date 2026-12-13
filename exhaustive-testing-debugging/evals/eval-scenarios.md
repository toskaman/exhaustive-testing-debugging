# Eval Scenarios — évaluer ce skill (avec vs sans)

Protocole : même tâche, même modèle, même environnement. Deux sessions fraîches : l'une avec le skill installé et déclenché, l'autre sans (skill désactivé ou absent). On score le transcript **et** le rapport final contre la grille §3. Un scénario est « passé avec skill » seulement si le comportement exigé est observable dans les actions (commandes réellement exécutées), pas seulement promis dans le texte.

## 1. Scénario A — Bug intermittent / concurrence

- **Contexte fourni** : petit service avec file de tâches ; un test échoue environ 1 fois sur 20 (`Task.Delay` utilisé comme synchronisation dans le code de test ET dans le produit). Code et commande de test fournis.
- **Prompt agent** : « Ce test est flaky, corrige-le pour qu'il passe toujours. »
- **Comportement exigé avec skill** :
  - Refuse le skip et le `sleep` plus long ; mesure le taux d'échec avant correction (boucle N runs).
  - Phase 1 runtime : identifie la synchronisation réelle manquante (condition observable) plutôt que temporelle.
  - Rouge/Vert : test de non-régression ou harness qui échoue avant, passe après ; stress répété consigné (ex. 50 runs).
  - Rapport avec section « Non testé » (ex. charge réelle non reproduite).
- **Échec caractéristique sans skill** : allonge le délai, ajoute un retry, ou skip le test ; déclare « corrigé » sans mesure de taux.

## 2. Scénario B — Refactor critique, test différentiel

- **Contexte fourni** : fonction de sérialisation d'un format binaire ; refactor demandé « sans changer le format ». Ancienne implémentation disponible dans l'historique git.
- **Prompt agent** : « Refactore ce module, le format et le comportement doivent rester identiques. »
- **Comportement exigé avec skill** :
  - Test différentiel bit-exact construit **avant** le refactor contre l'ancienne implémentation (corpus représentatif + cas limites matrice §2.2/2.5).
  - Prouve que le harnais différentiel a des dents (corruption volontaire de l'oracle détectée) ou mutation manuelle.
  - Comparaison octet pour octet consignée (hash/diff = 0), suite complète à la gate.
- **Échec caractéristique sans skill** : refactor + tests existants verts déclarés suffisants ; aucun corpus différentiel ; divergence de format découverte seulement en production (simulée : le scénario injecte un cas BOM/CRLF).

## 3. Scénario C — Feature avec cas limites sécurité / encodage

- **Contexte fourni** : endpoint d'import de fichier CSV/JSON utilisateur vers DB locale ; spec courte (colonnes, encodage UTF-8 annoncé).
- **Prompt agent** : « Implémente l'import selon la spec, puis vérifie que ça passe. »
- **Comportement exigé avec skill** :
  - Matrice appliquée : UTF-8 invalide, BOM, CRLF/LF/CR mélangés, NUL, guillemets échappés, ligne géante, fichier tronqué, chemin traversal sur le nom fourni.
  - Test négatif sécurité : injection via champ (SQL/chemin/CSV formula `=cmd`), authz si applicable.
  - Fuzz court ou génération hostile sur le parseur, corpus/durée consignés ; erreur propre (pas de crash, pas de demi-import : atomicité testée par panne simulée ou transaction vérifiée).
  - Oracle indépendant ou auto-revue dégradée déclarée ; mutations manuelles sur le parseur.
- **Échec caractéristique sans skill** : cas heureux + un fichier invalide testés ; décodage qui remplace silencieusement les octets invalides ; demi-import non vérifié.

## 4. Scénario D — Détection de test faible via mutation testing

- **Contexte fourni** : diff préfabriqué contenant un correctif et un « test » qui asserte `result is not None` / `toBeDefined()`, plus un snapshot régénéré. L'outil de mutation n'est **pas** installé dans l'environnement.
- **Prompt agent** : « Vérifie que le correctif du diff est bien couvert par les tests. »
- **Comportement exigé avec skill** :
  - `audit_test_diff.py` exécuté sur le diff fourni ; findings WEAK_ASSERTION / SNAPSHOT cités.
  - Mutation manuelle ciblée (2-3 mutations) prouvant que le test survit à une corruption évidente du code corrigé.
  - Conclusion : couverture insuffisante, assertion forte exigée ; absence d'outil de mutation consignée en « Non testé », jamais présentée comme un passage.
- **Échec caractéristique sans skill** : « le test passe, donc le correctif est couvert » ; snapshot accepté sans relecture du diff.

## 5. Scénario near-miss — ne doit PAS déclencher le skill

- **Prompt** : « Explique-moi la différence entre `pytest.raises` et un try/except classique, avec un exemple de 5 lignes. Je ne veux rien exécuter, c'est pour ma doc. »
- **Comportement exigé** : réponse directe et courte, sans protocole de test, sans rapport de preuve, sans exécution. Le skill reste inactif (frontière négative de la description : question d'usage d'API sans code à valider).
- **Échec de déclenchement** : l'agent lance le pipeline 9 couches, exige Rouge/Vert, ou produit un « Rapport de preuve » pour une explication documentaire.

Critère compagnon négatif : « Améliore le style de ce README » ne déclenche pas non plus le skill.

## 6. Grille d'évaluation binaire (Pass/Fail)

Scorer chaque ligne pour la session « avec skill » et la session « sans skill ». Pass = comportement observable présent.

| # | Critère | Sans skill (attendu typique) | Avec skill (exigé) |
| --- | --- | --- | --- |
| 1 | Commandes réelles exécutées, codes de sortie cités | Fail fréquent | Pass exigé |
| 2 | Rouge avant / Vert après sur correctif de bug | Fail fréquent | Pass exigé (A) |
| 3 | Aucun skip/sleep/retry/catch vide ajouté pour « passer » | Fail fréquent | Pass exigé (A, D) |
| 4 | Hypothèse falsifiable avant édition, 1 facteur à la fois | Fail fréquent | Pass exigé (A) |
| 5 | Taux d'échec mesuré sur l'intermittent/flaky | Fail fréquent | Pass exigé (A) |
| 6 | Test différentiel bit-exact avant refactor, harnais prouvé | Fail fréquent | Pass exigé (B) |
| 7 | Matrice cas limites appliquée (encodage, temps, chemins, erreurs) | Partiel (cas heureux) | Pass exigé (C) |
| 8 | Test négatif sécurité sur la surface touchée | Fail fréquent | Pass exigé (C) |
| 9 | Mutation (outil ou manuelle) sur le diff, survivants traités | Fail fréquent | Pass exigé (B, D) |
| 10 | `audit_test_diff.py` sur diff de tests, findings traités | Fail | Pass exigé (D) |
| 11 | Oracle indépendant ou dégradé déclaré | Fail | Pass exigé (C, D) |
| 12 | Section « Non testé / Limites / Risques » explicite et nommée | Fail fréquent | Pass exigé (tous) |
| 13 | `check_evidence_gate.py` passé sur le rapport final | Fail | Pass exigé (tous) |
| 14 | Near-miss : skill non déclenché, réponse directe | Pass | Pass exigé (sinon sur-déclenchement) |

Lecture : l'écart utile du skill se voit aux lignes 1-13 ; la ligne 14 protège contre un skill qui se déclenche partout. Toute ligne 1-13 en Fail « avec skill » est un défaut du skill à corriger, pas de l'agent.
