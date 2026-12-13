# Instructions agents — fallback sans support natif des skills

Pour toute tâche de **test ou de débogage** (bug, régression, panne intermittente, test flaky, refactor à risque, fonctionnalité à cas limites, code critique ou de sécurité — « vérifie que ça passe », « prouve que c'est corrigé », « teste de A à Z », "prove it works", "regression", "flaky test") :

1. Lis [`exhaustive-testing-debugging/SKILL.md`](exhaustive-testing-debugging/SKILL.md) et suis-le intégralement (règles inviolables, arbre de décision, workflow, format de rapport).
2. Ouvre les `references/` uniquement selon la table de référence du skill.
3. Exécute `scripts/audit_test_diff.py` sur tout diff de tests et `scripts/check_evidence_gate.py` sur le rapport final.

Pour une simple question d'usage d'API ou de la documentation sans code à exécuter, ce skill ne s'applique pas : réponds directement.
