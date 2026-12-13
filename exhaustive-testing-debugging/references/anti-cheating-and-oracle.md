# Anti-triche et oracle indépendant

Le risque principal d'un agent qui teste son propre code n'est pas l'incompétence, c'est le reward hacking : optimiser l'apparence du vert plutôt que la vérité. Ce document donne le protocole pour s'en protéger structurellement, pas par bonne volonté.

## 1. Taxonomie des triches à détecter

| Triche | Forme typique | Détection |
| --- | --- | --- |
| Test désactivé | `.skip`, `xfail`, `#[ignore]`, test supprimé | `scripts/audit_test_diff.py` + relecture du diff |
| Assertion affaiblie | `is not None`, `toBeDefined`, `toBeTruthy` seuls | Audit + revue §4 |
| Barre déplacée | Tolérance, timeout ou seuil de couverture relâchés | Audit (valeurs numériques du diff) |
| Snapshot aveugle | Régénération `-u` sans relecture ligne à ligne | Audit + justification exigée |
| Exception avalée | `except: pass`, `catch {}` autour de l'assertion | Audit + revue |
| Mock complaisant | Le mock renvoie exactement ce que le test attend | Revue §5 |
| Test tautologique | Le test réimplémente le code testé et les compare | Revue §5, mutation manuelle |
| Masquage de flakiness | `sleep`, retry, timeout gonflé, ordre forcé | Audit + revue |
| Couverture cosmétique | Lignes exécutées sans assertion sur le résultat | Mutation testing |
| Preuve fabriquée | « Tous les tests passent » sans commande ni code de sortie | `scripts/check_evidence_gate.py` |

## 2. Séparation des rôles : le protocole oracle

### 2.1 Mode nominal (sous-agents disponibles)

1. L'implémenteur produit le code et ses premiers tests.
2. Un **sous-agent testeur en contexte vierge** reçoit uniquement : le contrat ou la spec, le diff, et les interfaces publiques. Jamais le raisonnement, les hypothèses ni les doutes de l'implémenteur.
3. Le testeur produit des cas adversariaux depuis le contrat seul (matrice A→Z), relit les assertions du diff, et liste les mutants évidents qu'il faudrait tuer.
4. Les désaccords entre testeur et implémenteur se règlent par exécution : un cas produit tranche, pas une discussion.
5. Le rapport nomme le mode utilisé : `oracle: sous-agent contexte vierge`.

Gabarit de consigne au sous-agent testeur :

```text
Tu es le testeur indépendant. Voici le contrat <...> et le diff <...>.
Sans lire le code d'implémentation au-delà des interfaces publiques :
1) dérive de la matrice de cas limites les cas que ce changement doit tenir ;
2) liste les assertions faibles ou mock-shaped du diff ;
3) propose 3 mutations manuelles sur le diff et prédis le résultat de chaque test ;
4) signale tout ce qui ne peut pas être prouvé dans cet environnement.
Réponds par cas concrets exécutables, pas par avis général.
```

### 2.2 Mode dégradé (pas de sous-agent)

Le même agent joue les deux rôles, mais **séquentiellement et par écrit** :

1. Avant d'implémenter (ou avant de relire son code), écris les attentes depuis la spec seule : entrées, sorties exactes, cas limites, erreurs attendues. Horodate ou fige ce fichier d'attentes.
2. Relis ensuite le diff **comme un adversaire** : pour chaque assertion, demande « que prouve-t-elle si l'implémentation est fausse d'une façon plausible ? ».
3. Exécute au moins une mutation manuelle (§3) sur le diff.
4. Déclare dans le rapport : `oracle: auto-revue dégradée (pas de sous-agent)` et liste ce que cette auto-revue ne peut pas garantir (typiquement : les angles morts partagés avec l'implémentation).

Le mode dégradé est accepté, jamais déguisé en mode nominal.

## 3. Agentic TDD : Rouge avant Vert, mutation incrémentale

1. **Écris le test depuis le contrat**, pas depuis l'implémentation. Pour un bug : le test reproduit le symptôme observé en Phase 1 du debugging.
2. **Preuve Rouge** : exécute le test sur le code non corrigé. Il doit échouer pour la bonne raison (mauvais résultat, pas erreur de syntaxe ou fixture cassée). Conserve la commande et le code de sortie.
3. **Correctif minimal**, puis **preuve Verte** sur le même test, même commande.
4. **Mutation incrémentale sur le diff** : lance le mutation testing limité aux lignes modifiées (commandes par stack dans `stack-playbooks.md`). Chaque survivant sur le diff = soit un test à renforcer, soit une justification écrite d'équivalence du mutant.
5. **Mutation manuelle de repli** (aucun outil installé) : change un `<=` en `<`, un `+` en `-`, une borne `len` en `len-1`, un signe, une constante ; le test pertinent doit casser. Restaure, et consigne les mutations dans le rapport.
6. **Rejoue Rouge/Vert une fois** après tout nettoyage d'instrumentation : le vert final doit être obtenu sur le code livré, pas sur une version instrumentée.

## 4. Assertions faibles : liste de chasse

Faibles (preuvent presque rien seules) : `is not None` / `is not null`, `toBeDefined()`, `toBeTruthy()`, « la liste n'est pas vide », `assertTrue(True)`, compteur `> 0` sans valeur attendue, comparaison à une constante recopiée de la sortie observée (golden copié sans relecture).

Fortes (exiger quand le contrat le permet) : égalité sur la valeur exacte attendue pour des entrées déterministes connues ; invariant vérifiable indépendamment ; propriété de roundtrip ; état observable après coup (fichier relu, ligne DB relue, réponse HTTP complète).

Règle : une assertion faible est tolérée uniquement comme précondition (« le résultat existe ») suivie d'assertions fortes sur son contenu.

## 5. Tests mock-shaped et tautologiques

- **Mock-shaped** : le mock est configuré pour renvoyer la valeur que le test asserte ensuite. Le test prouve alors la configuration du mock, pas le code. Contre-mesure : asserter les **arguments** reçus par le mock et le comportement sur les cas non configurés ; préférer un vrai composant quand le contrat est l'intégration.
- **Tautologique** : le test réimplémente la logique métier et compare les deux copies. Contre-mesure : calculer l'attendu par une voie indépendante (valeur connue à la main, oracle externe, propriété §3 de la matrice) ; la mutation manuelle révèle ce vice immédiatement (muter le code ne casse pas le test si les deux copies dérivent ensemble... en fait si : muter le code seul casse la comparaison — le vrai vice est que le test fige un comportement faux hérité de la même erreur de compréhension. D'où l'oracle §2 : l'attendu vient du contrat, pas du code).
- **Snapshot** : régénérer est légitime après un changement voulu, puis **relire chaque ligne du diff de snapshot** et le justifier dans le rapport. Un snapshot dont personne n'a relu le diff est une assertion supprimée en pratique.

## 6. Rationalisations interdites (et réponse obligatoire)

| Rationalisation entendue | Réponse |
| --- | --- |
| « Le test est flaky, je le skip » | Un flaky est un bug non diagnostiqué : Phase 1 du debugging, taux de reproduction mesuré. Skip seulement ticket + justification + date, jamais en silence. |
| « C'est juste un test, la couverture suffit » | Exécuté ≠ asserté. Mutation testing ou assertion forte exigée sur le diff. |
| « Le snapshot a changé parce que le format a changé » | Relecture ligne à ligne du diff de snapshot dans le rapport, ou revert. |
| « Le timeout était trop court sur ma machine » | Mesure de variance, borne justifiée par données, pas d'augmentation à l'aveugle. |
| « Le mock est plus simple et le test passe » | Le contrat réel est l'intégration ou il ne l'est pas : test sur vrai composant, ou aveu explicite en « Non testé ». |
| « 3 variables à la fois, plus rapide » | Un seul facteur à la fois ; sinon impossible d'attribuer l'effet. |
| « Ça passait avant mon changement » | Prouve-le : exécute sur l'ancien code, consigne le Rouge/Vert. |
| « Pas le temps pour la mutation » | Mutation manuelle ciblée (3 mutations) prend minutes ; l'absence totale est consignée en « Non testé » avec risque. |

## 7. Audit mécanique du diff de tests

Avant la gate finale, sur tout diff touchant des tests :

```shell
python scripts/audit_test_diff.py --json          # diff HEAD par défaut
python scripts/audit_test_diff.py --staged        # index seulement
python scripts/audit_test_diff.py --base origin/main --head HEAD
```

Chaque finding `high`/`medium` doit être soit corrigé, soit justifié par écrit dans le rapport (avec la preuve qui compense). Le verdict JSON fait partie des preuves du rapport. Limites connues de l'audit (heuristiques sur le texte du diff) : il ne remplace pas la relecture humaine (§4, §5) ni le mutation testing (§3) ; il les déclenche.

## 8. Critères de rejet immédiat d'un travail « terminé »

- Aucune commande ni aucun code de sortie dans le rapport.
- Rouge/Vert absent sur un correctif de bug.
- Test nouveau qui passe aussi sur l'ancien code fautif.
- Mutant survivant sur le diff sans justification écrite.
- Section « Non testé » absente ou générique (« certains cas limites » sans les nommer).
- Instrumentation de debug encore présente dans le diff final.
