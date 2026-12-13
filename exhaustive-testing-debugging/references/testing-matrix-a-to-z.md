# Testing Matrix A to Z — les 9 couches et la matrice des cas limites

Référence de conception des cas. À lire avant d'écrire des tests sur une feature, un refactor ou un correctif. Chaque couche se termine par la preuve minimale exigible ; une couche non couverte doit être nommée dans « Non testé » du rapport final.

## 1. Les 9 couches

| # | Couche | Question couverte | Preuve minimale |
| --- | --- | --- | --- |
| 1 | Statique | Le code est-il bien formé, typé, sans secret ni CVE connue ? | Commandes type/lint/SAST + codes de sortie |
| 2 | Unitaire + cas limites | Le comportement est-il juste sur les entrées normales et extrêmes ? | Cas de la matrice §2 exécutés, compteurs |
| 3 | Property-based | Les invariants tiennent sur tout l'espace d'entrées échantillonné ? | Propriétés §3, seeds fixés, nb d'exemples |
| 4 | Fuzzing | Des entrées hostiles ou corrompues cassent-elles le parseur ? | Corpus, durée, aucun crash ou crash corrigé |
| 5 | Mutation | Les tests cassent-ils quand le code est corrompu exprès ? | Score sur le diff ou mutations manuelles listées |
| 6 | Intégration & contrats | Les vrais composants collaborent-ils (DB, FS, réseau, formats) ? | Tests sur vrais médias, migrations aller-retour |
| 7 | Différentiel / bit-exact | La nouvelle implémentation égale-t-elle l'oracle, octet pour octet si requis ? | Corpus, outil de comparaison, diffs = 0 |
| 8 | Concurrence & résilience | Races, deadlocks, pannes et non-déterminisme sont-ils maîtrisés ? | Stress répété, seeds, injections de pannes |
| 9 | Système / E2E / runtime | Le parcours réel utilisateur fonctionne-t-il, sans fuite ni régression perf ? | Traces CLI/navigateur inspectées, mesures avant/après |

## 2. Matrice exhaustive des cas limites

Coche mentalement chaque ligne applicable au périmètre ; toute ligne applicable non testée part en « Non testé ».

### 2.1 Valeurs et nombres

| Cas | À vérifier |
| --- | --- |
| null, None, nil, undefined, absent vs présent-vide | Pas de crash, sémantique documentée et stable |
| Chaîne vide, collection vide, 0, -0, False | Chemins « vide » réellement exécutés, pas contournés |
| Bornes entières : min, max, min-1, max+1, ±2^31, ±2^63 | Overflow, wrap, saturation ou erreur explicite — jamais silencieux |
| Flottants : NaN, +Inf, -Inf, dénormaux | Propagation voulue, pas de comparaison piégeuse (`NaN != NaN`) |
| Arithmétique flottante : 0.1 + 0.2, sommes longues, arrondis | Tolérance justifiée et bornée, jamais `==` sur calculé |
| Division par zéro, modulo zéro, racine négative | Erreur métier ou exception typée, pas de crash natif |
| Très grands nombres, bigints, décimaux monétaires | Pas de perte de précision silencieuse, arrondi documenté |
| Index : -1, len, len+1, plage inversée | Hors-borne propre, pas d'accès mémoire hasardeux |
| Dates invalides en entrée numérique (mois 13, jour 0) | Rejet explicite avec l'entrée fautive dans le message |

### 2.2 Texte, encodage, fissures Unicode

| Cas | À vérifier |
| --- | --- |
| UTF-8 invalide (octets tronqués, surlongs, 0xFF) | Erreur de décodage propre, jamais de remplacement silencieux |
| BOM UTF-8 en tête de fichier/entrée | Accepté ou rejeté explicitement, jamais collé au 1er token |
| CRLF, LF, CR seul, mélangés | Parse identique, pas de `\r` parasite en fin de champ |
| Caractère NUL dans une chaîne | Pas de troncature C silencieuse, rejet ou échappement |
| Unicode combinant : `e` + ́ vs `é` précomposé | Comparaison et hachage stables (normalisation NFC/NFD choisie) |
| Emoji, ZWJ, flags, RTL (hébreu/arabe), direction mixte | Affichage, longueur (points de code ≠ octets ≠ colonnes), JSON valides |
| Surrogates isolés (UTF-16), caractères privés | Rejet ou passage sûr selon le format cible |
| Contrôle : ESC, BEL, ANSI injectés | Pas d'injection terminal possible via les logs/messages |
| Très longue chaîne, longue ligne unique | Pas de limite cachée, perf bornée, pas de troncature silencieuse |
| Espaces : leading/trailing, tabs, NBSP (U+00A0), espaces Unicode | Trim documenté, jamais de trim surprise sur données |
| Identifiants : casse, accents dans noms de fichiers | Comparaison cohérente avec l'OS cible (voir §2.4) |

### 2.3 Temps, horloges, fuseaux horaires

| Cas | À vérifier |
| --- | --- |
| Epoch 0, dates pré-1970, dates lointaines (2100+) | Pas d'underflow ni de `time_t` débordant |
| DST spring-forward : heure locale inexistante (02:30) | Comportement défini (décalage ou rejet), pas de crash |
| DST fall-back : heure locale ambiguë (01:30 répétée) | Désambiguïsation par offset explicite, pas par ordre d'arrivée |
| Sauts de fuseau, voyages, changements d'horaire serveur | Comparaison en instant absolu (UTC/monotone), jamais en heure locale |
| Horloge murale qui recule (NTP, réglage manuel) | Durées mesurées en horloge monotone, délais jamais négatifs |
| Horloge qui avance brutalement, leap second | Timeouts et TTL bornés, pas de boucle infinie |
| Timers : échéance passé, égalité exacte, très grand délai | Ordre et bornes vérifiés, pas de débordement de compteurs |
| Tests dépendants de « maintenant » | Horloge injectée ou figée ; un test qui dépend de l'heure réelle est flaky par construction |
| Sérialisation de dates (ISO 8601, offsets, `Z` vs `+00:00`) | Roundtrip aller-retour sans perte, format stable |

### 2.4 Chemins, système de fichiers, OS

| Cas | À vérifier |
| --- | --- |
| Chemins relatifs/absolus, `.` et `..`, slash final | Résolution identique cross-OS, pas de double préfixe |
| Espaces, accents, emoji dans les chemins | Ouverture réelle, pas de découpage sur espace |
| NFC vs NFD (macOS) sur le même nom | Égalité de fichiers stable sur l'OS cible |
| Sensibilité à la casse (Windows FAT/NTFS vs Linux) | Comportement testé sur l'OS livré, ou normalisé explicitement |
| Noms réservés Windows : CON, PRN, AUX, NUL, COM1, LPT1 | Rejet ou contournement explicite, jamais de device surprise |
| Trailing dot/space Windows (`fichier.`, `fichier `) | Normalisation connue, pas de collision silencieuse |
| Chemins longs > 260 car. (Windows), arborescences profondes | Pas de troncature, erreur propre au-delà des limites documentées |
| Symlinks, junctions, boucles de liens | Suivi borné, pas de boucle infinie, pas d'échappement de sandbox |
| Permissions : lecture seule, dossier sans droit d'écriture | Erreur propre et message actionnable, pas de crash |
| Parent manquant, fichier = répertoire et inverse | Erreur typée, pas de corruption partielle laissée |
| Fichier verrouillé / ouvert exclusivement (Windows) | Gestion du partage et du retry borné explicite |
| `../` dans une entrée utilisateur (path traversal) | Confinement à la racine prévue, test d'évasion obligatoire |
| Fins de ligne et permissions des fichiers produits (CRLF vs LF, exécutable) | Format livré conforme au contrat |
| Dossier temporaire saturé, quota disque | Voir §2.5 injection de pannes |

### 2.5 Erreurs, I/O, réseau, ressources

| Cas | À vérifier |
| --- | --- |
| Disque plein pendant une écriture | Pas de fichier tronqué présenté comme valide ; atomicité (écriture temporaire + rename) prouvée par test de panne |
| Crash / kill -9 entre écriture et commit | État relu cohérent au redémarrage, pas de demi-état |
| Réseau : timeout, reset, DNS en échec, réponse partielle | Erreur typée, retry seulement si idempotent et borné |
| Payload tronqué, Content-Length menti, gzip corrompu | Détection et rejet, pas de données partielles consommées |
| DB : contrainte violée, transaction en conflit, migration interrompue | Rollback ou reprise propre, pas de doublon silencieux |
| Fichier inexistant, permission refusée, lock occupé | Messages distincts, pas un `except` fourre-tout |
| Entrée géante / décompression bombe (zip bomb) | Limites de taille et de ratio explicites avant allocation |
| Épuisement FD/handles, temps d'ouverture en boucle | Fermeture systématique (context managers / defer / RAII), fuite mesurée |
| File d'attente pleine, backpressure | Comportement dégradé choisi et testé, pas de perte silencieuse |
| Signaux : SIGINT/SIGTERM pendant un traitement | Nettoyage, état cohérent, code de sortie conventionnel |
| Locale différente (virgule décimale, tri, casse turque `i`) | Parsing indépendant de la locale, ou locale épinglée |

### 2.6 Concurrence et ordre

| Cas | À vérifier |
| --- | --- |
| Accès simultanés à un état partagé | Pas de race : stress répété avec détecteur de races quand disponible |
| Ordre d'arrivée inversé (messages, callbacks, threads) | Sémantique d'ordre définie, pas dépendante du scheduling |
| Réentrance et rappels pendant une itération | Snapshot ou verrou documenté, pas de modification-en-cours |
| Deadlock par ordre de verrous incohérent | Ordre global unique, timeout de détection en test |
| Annulation pendant une opération longue | État intermédiaire propre, pas de ressource orpheline |
| Temps d'horloge partagé entre threads | Monotone seule pour les durées, jamais l'heure murale partagée |

### 2.7 Sécurité des entrées et frontières

| Cas | À vérifier |
| --- | --- |
| Injection SQL/NoSQL, shell, template, header (CRLF header injection) | Paramétrage systématique, test d'entrée hostile obligatoire |
| XSS / contenu non échappé dans logs, HTML, terminal | Encodage par contexte prouvé sur payloads réels |
| Authz : accès à la ressource d'un autre sujet | Test négatif explicite (403/404 selon contrat), jamais seulement le cas heureux |
| Entrées hostiles : profondeur JSON, entités XML (XXE), regex catastrophique (ReDoS) | Limites et désactivations vérifiées |
| Secrets dans logs, messages d'erreur, artefacts | Aucun secret en sortie, masquage prouvé |
| Algorithmes : comparaison de secrets en temps variable | Comparaison constante quand le secret est comparé |
| Désérialisation non fiable (pickle, eval, ObjectInputStream) | Format sûr ou validation stricte avant usage |

## 3. Catalogue de propriétés (property-based testing)

Formule au moins une propriété par fonction pure ou transformation du périmètre. Exemples transposables :

- **Roundtrip** : `decode(encode(x)) == x` pour tout `x` valide ; `parse(format(x)) == x` pour dates et nombres.
- **Idempotence** : appliquer deux fois = appliquer une fois (normalisation, migration, réparation, formatage).
- **Invariants de structure** : taille, tri, unicité, somme conservée, comptes cohérents après transformation.
- **Lois algébriques du domaine** : commutativité/associativité quand elles sont promises, neutralité de l'élément vide, distributivité si applicable.
- **Métamorphiques** : permuter les entrées permute la sortie de la même façon ; ajouter un élément neutre ne change pas le résultat.
- **Monotonie des bornes** : entrée plus grande ⇒ sortie bornée comme prévu ; jamais d'exception non typée sur l'espace généré.
- **Non-crash** : toute entrée générée (y compris malformée) produit soit un résultat valide, soit une erreur typée — jamais un crash, une boucle infinie ou une corruption.
- **Stabilité d'encodage** : la sortie est de l'UTF-8 valide, sans BOM parasite, avec les fins de ligne du contrat.

Règles : seed fixé et consigné dans le rapport, contre-exemple stocké en régression déterministe dès qu'un bug est trouvé, `deadline`/timeout de génération explicite pour éviter les suites lentes silencieuses.

## 4. Fuzzing : minimum exigible

- Cibles : tout parseur d'entrée externe (fichiers, réseau, IPC, formats binaires), tout décodeur, tout code touchant des octets hostiles.
- Consignes : corpus initial construit depuis les cas de la matrice §2 + mutations, durée et nombre d'exécutions notés, crash = bug avec reproduction minimisée ajoutée au corpus.
- Un fuzzage de 10 secondes sans crash n'est pas une preuve ; c'est un signal faible à déclarer tel quel.

## 5. Couverture et perf : pièges de lecture

- Un pourcentage de couverture n'est pas une preuve de correction : il mesure l'exécution, pas l'assertion. Des lignes couvertes sans assertion forte valent zéro.
- Les seuils de couverture ne se baissent jamais pour passer (voir `anti-cheating-and-oracle.md`).
- Perf : mesure avant/après sur la même machine et le même corpus, médiane de plusieurs runs, jamais un seul run ; une « optimisation » sans mesure avant/après n'est pas prouvée.

## 6. Checklist de sortie par périmètre

Avant la gate finale, réponds par écrit (dans le rapport) pour chaque ligne applicable : testée avec preuve, ou non testée avec raison.

- [ ] Statique bloquant vert (types, lint, SAST, secrets, CVE) ou écart nommé.
- [ ] Cas limites §2 applicables couverts, y compris les chemins d'erreur.
- [ ] Propriétés §3 sur les transformations pures du périmètre.
- [ ] Fuzzing sur les parseurs du périmètre, ou absence justifiée.
- [ ] Mutation sur le diff : score ou mutations manuelles, survivants traités.
- [ ] Intégration sur vrais DB/FS/réseau quand le contrat l'exige ; migrations testées dans les deux sens.
- [ ] Différentiel contre oracle pour refactor/optimisation ; corruption de l'ancienne implémentation détectée si le test différentie vraiment.
- [ ] Concurrence stressée et répétée ; seeds fixés ; pannes injectées quand l'atomicité est promise.
- [ ] E2E réel avec trace inspectée ; fuites et perf mesurées quand le risque existe ; tests négatifs de sécurité sur les surfaces touchées.
