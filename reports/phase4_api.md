# ReclaML — Intégration et contrôle de l’API REST

**EMSI Casablanca · 5ème année ingénieur IA et Data · Walid Faddol**
Développement et déploiement d’applications intelligentes · Sujet 5 · Phase 4 · 30 décembre 2026

## Décision

La régression logistique de phase 3 devient la valeur par défaut du service local. La sélection scientifique avait été arrêtée sur la validation. L’intégration vérifie l’identité des artefacts, la compatibilité des réponses, la stabilité et le coût des requêtes. Aucun apprentissage ni nouvelle prédiction sur le jeu de test n’a été effectué.

| Modèle | Version | Variables | Exactitude historique | F1 macro historique |
|---|---|---:|---:|---:|
| SGD à perte logistique | c59f63846f98 | 17 523 | 84,03 % | 81,68 % |
| Régression logistique, C = 2, L2 | 32df0cd2539f | 90 000 | 84,47 % | 82,05 % |

Les performances sont reprises des [résultats historiques](results.json) et de la [campagne de phase 3](phase3_results.json). Le test a été réutilisé en phase 3. Les écarts ne démontrent pas une généralisation sur une nouvelle population. La régression logistique utilise un vocabulaire d’unigrammes et de bigrammes, un minimum de trois documents par terme, une fréquence sous-linéaire et une normalisation L2.

## Audit et architecture

Le dépôt initial était propre. L’historique local comprend les commits 3ff233a, ef4fd31 et c46a1a8. Les 22 tests initiaux ont réussi. L’API d’origine servait le SGD et renvoyait 401 sans clé puis 200 avec clé. Le code réunissait chargement à l’import, sécurité, contrats et routes. Le lancement pouvait déclencher un entraînement si un fichier manquait. Il n’y avait pas de sonde de disponibilité distincte, de quota ni de plafond global des octets avant décodage. Le seuil était codé en dur, y compris dans le message du navigateur.

Le point d’entrée reste `src.api:app`. Le serveur charge une seule paire vectoriseur et modèle au démarrage de chaque processus. Les modules sont indépendants des scripts d’entraînement.

| Module de src | Rôle |
|---|---|
| api.py | Fabrique FastAPI, cycle de vie, ressources locales Swagger et ReDoc |
| config.py | Paramètres, validation de la clé, limites et profil actif |
| ml_service.py | Registre fermé, contrôle des octets, compatibilité, top 3 et classement vectorisé |
| schemas.py et routes.py | Entrées et sorties Pydantic, API /api/v1 et alias historiques |
| auth.py | Authentification et fenêtres glissantes |
| middleware.py, errors.py, audit.py | Contrôle du transport, erreurs uniformes et journal JSON |
| preprocess.py et rag.py | Normalisation partagée et recherche documentaire existante |

Un même enregistrement de métadonnées associe à chaque modèle un fichier approuvé, une empreinte, les dimensions, le type attendu et les résultats historiques. Les octets contrôlés sont transmis à joblib en mémoire. La classe, le vocabulaire, les poids IDF, l’ordre des huit familles et les probabilités sont contrôlés. Un échec donne 503 sur la disponibilité et la classification. Aucun changement de modèle ne se fait à l’insu de l’opérateur.

**Retour arrière.** Arrêter le serveur, lancer `RECLAML_MODEL=sgd bash scripts/start.sh`, vérifier la version de `/ready` puis envoyer le récit fictif du guide. Pour restaurer la régression logistique, utiliser `RECLAML_MODEL=logistic bash scripts/start.sh` après arrêt. Les deux binaires restent locaux et sont exclus de Git.

## Étude du seuil de relecture

La fonction de préparation historique reconstruit les partitions. Seuls les 18 000 textes normalisés de validation passent dans le modèle candidat. Les empreintes ordonnées de l’échantillon et des trois partitions ont été vérifiées après optimisation du nettoyage. Aucun de ces 18 000 textes n’a moins de deux caractéristiques actives ou moins de 15 caractères nettoyés. L’étude du seuil est indépendante des plafonds de longueur brute de l’API.

Une décision est dite acceptée quand son meilleur score est supérieur ou égal au seuil. La couverture est la fraction acceptée. L’exactitude conditionnelle est la part correcte de ce sous-ensemble. Les autres demandes sont signalées pour relecture. Aucune hypothèse de correction parfaite par un humain n’est faite.

| Seuil | Acceptées | Couverture | À relire | Part à relire | Exactitude acceptée | Erreurs acceptées |
|---:|---:|---:|---:|---:|---:|---:|
| 50 % | 16 106 | 89,48 % | 1 894 | 10,52 % | 88,68 % | 1 824 |
| **60 %** | **14 666** | **81,48 %** | **3 334** | **18,52 %** | **91,12 %** | **1 303** |
| 70 % | 13 179 | 73,22 % | 4 821 | 26,78 % | 92,95 % | 929 |
| 75 % | 12 306 | 68,37 % | 5 694 | 31,63 % | 94,04 % | 734 |
| 80 % | 11 269 | 62,61 % | 6 731 | 37,39 % | 95,01 % | 562 |
| 90 % | 8 386 | 46,59 % | 9 614 | 53,41 % | 96,94 % | 257 |

![Couverture et exactitude des décisions acceptées](figures/phase4/01_seuil_couverture.png)

Hypothèse de démonstration, une équipe peut relire au plus 20 % du flux. Parmi les six seuils comparés, 60 % offre l’exactitude acceptée la plus élevée sous cette contrainte. Passer à 70 % retire 374 erreurs du flux accepté mais ajoute 1 487 relectures. Le réglage est configurable par `RECLAML_THRESHOLD`. Ce choix n’est pas un optimum économique. Le coût réel des erreurs et la capacité opérationnelle restent à établir.

### Familles minoritaires

Chaque cellule indique la couverture puis l’exactitude parmi les acceptées, en pourcentage. La famille est définie par l’étiquette réelle. Les dénominateurs sont 1 063, 350 et 1 089 respectivement.

| Seuil | Autres prêts | Transferts | Prêts étudiants |
|---:|---:|---:|---:|
| 50 % | 75,45 / 73,32 | 72,29 / 72,33 | 87,14 / 88,94 |
| 60 % | 61,52 / 76,91 | 60,00 / 76,19 | 78,24 / 90,73 |
| 70 % | 48,92 / 78,27 | 49,71 / 79,31 | 69,88 / 93,17 |
| 75 % | 44,68 / 80,63 | 44,00 / 81,82 | 65,84 / 94,28 |
| 80 % | 37,25 / 82,07 | 37,71 / 83,33 | 60,42 / 95,44 |
| 90 % | 20,41 / 83,87 | 22,86 / 90,00 | 45,64 / 97,38 |

À 60 %, 140 des 350 transferts sont signalés et 50 des 210 acceptés sont mal orientés. Pour les autres prêts, 409 relectures et 151 erreurs acceptées sont observées. Pour les prêts étudiants, les effectifs sont 237 et 79. La moyenne globale masque donc une charge de relecture et un risque résiduel inégaux. La validation a déjà servi à la sélection de phase 3. Ces estimations restent descriptives.

## Choix de la longueur

Le CSV complet a été relu en flux, sans exporter les récits. Les longueurs sont mesurées après retrait des espaces extérieurs sur les 383 564 récits non vides, dont 51 ont moins de 15 caractères. La couverture ci-dessous concerne la longueur seule. Le contenu, les variables reconnues et le plafond en octets peuvent conduire à d’autres rejets.

| Plafond | Au-dessus | De 15 au plafond | Part des non-vides | P95 logistique |
|---:|---:|---:|---:|---:|
| 6 000 | 2 398 | 381 115 | 99,362 % | 1,186 ms |
| 10 000 | 587 | 382 926 | 99,834 % | 1,518 ms |
| 15 000 | 177 | 383 336 | 99,941 % | 1,893 ms |

![Latence selon la longueur des textes](figures/phase4/03_longueurs.png)

Le plafond v1 de **10 000 caractères** récupère 1 811 textes par rapport à 6 000. Les 5 000 caractères supplémentaires du dernier scénario n’en ajoutent que 410, tout en augmentant de moitié le volume maximal de caractères par lot. Le maximum RSS échantillonné du processus logistique passe de 293,14 à 293,22 puis 293,36 Mio sur ces essais individuels. Ces petits écarts ne mesurent pas une allocation par requête. Le plafond global de 512 Kio couvre également le JSON, ses échappements et les lots. L’interface et l’alias /predict conservent 6 000 caractères. Les dépassements sont refusés sans troncature.

Le motif des courriels cherchait le même suffixe à de multiples positions dans les chaînes sans espace. Le début de recherche a été limité au début d’un bloc non blanc. Les compteurs et empreintes des trois partitions sont identiques à la référence après changement. Un test synthétique vérifie aussi l’équivalence sur plusieurs formes de masquage et de liens.

## Mesures HTTP réelles

Les deux processus Uvicorn ont été lancés successivement sur des ports locaux éphémères avec Python 3.14.5, scikit-learn 1.9.0 et architecture arm64. Même générateur de textes fictifs, même authentification temporaire, connexion HTTPX persistante et appels séquentiels. Les journaux JSON ont été produits sans conservation. Pour chaque scénario, 10 appels d’échauffement précèdent 120 mesures. Cela représente 1 680 requêtes chronométrées, hors échauffements et contrôles. Le chronomètre couvre la création de la requête HTTP, le transfert, le traitement complet du serveur et la lecture du corps de réponse par le client, hors décodage JSON client.

L’environnement de mesure autorise 15 000 caractères et 3 000 appels par minute par quota de classification. Ces réglages restent dans le script. Le serveur normal conserve les protections du [guide API](../docs/API.md). Critères techniques de démonstration retenus dans le script, aucune erreur, écart de score inférieur à 10⁻¹² et P95 sous 100 ms en individuel et 200 ms par lot. Ces bornes locales ne sont pas des engagements de service.

| Modèle | Caractères × lot | Moyenne ms | Médiane ms | P95 ms | P99 ms |
|---|---:|---:|---:|---:|---:|
| SGD | 200 × 1 | 0,735 | 0,729 | 0,821 | 0,895 |
| SGD | 1 000 × 1 | 0,781 | 0,771 | 0,823 | 0,967 |
| SGD | 6 000 × 1 | 1,064 | 1,057 | 1,115 | 1,162 |
| SGD | 10 000 × 1 | 1,299 | 1,287 | 1,390 | 1,477 |
| SGD | 15 000 × 1 | 1,577 | 1,569 | 1,645 | 1,711 |
| SGD | 1 000 × 10 | 1,382 | 1,364 | 1,464 | 1,641 |
| SGD | 10 000 × 10 | 6,544 | 6,525 | 6,770 | 6,854 |
| Logistique | 200 × 1 | 0,678 | 0,672 | 0,738 | 0,779 |
| Logistique | 1 000 × 1 | 0,734 | 0,728 | 0,789 | 0,836 |
| Logistique | 6 000 × 1 | 1,126 | 1,120 | 1,186 | 1,211 |
| Logistique | 10 000 × 1 | 1,440 | 1,431 | 1,518 | 1,592 |
| Logistique | 15 000 × 1 | 1,825 | 1,818 | 1,893 | 1,949 |
| Logistique | 1 000 × 10 | 1,513 | 1,505 | 1,572 | 1,603 |
| Logistique | 10 000 × 10 | 8,563 | 8,572 | 8,732 | 8,790 |

![Comparaison des latences sur des requêtes HTTP](figures/phase4/02_latences.png)

| Indicateur | SGD | Logistique |
|---|---:|---:|
| Chargement, intégrité et prédiction de contrôle, une mesure | 29,82 ms | 150,67 ms |
| Mémoire résidente du processus prêt | 226,41 Mio | 292,48 Mio |
| Maximum résidant échantillonné | 227,47 Mio | 293,48 Mio |
| Erreurs sur appels mesurés | 0 / 840 | 0 / 840 |
| Exemples réels d’inférence sur entrées fictives, top 3 identique au calcul direct | 16 / 16 | 16 / 16 |
| Écart absolu maximal des scores | 0 | 0 |

Le nouveau service demande environ 66 Mio de mémoire résidente supplémentaires. L’écart est modeste sur les textes courts et plus visible pour dix textes de 10 000 caractères. Le P99 est indicatif avec seulement 120 mesures par scénario. Le test ne couvre ni concurrence élevée, ni TLS, ni réseau distant, ni GC contrôlé. Les phrases synthétiques répétées ont une diversité lexicale limitée. Le RSS échantillonné tous les dix appels inclut l’interpréteur et les bibliothèques. Il ne représente pas un pic garanti.

## Sécurité, vérifications et réserves

Le serveur refuse les origines étrangères. La clé partagée est comparée par une fonction dédiée en temps constant, après validation de sa forme au démarrage. Le contrôle du corps ne dépend pas uniquement de Content-Length. Les erreurs n’incluent ni données d’entrée ni exception. Les journaux structurés excluent le contenu, les paramètres d’URL, les en-têtes et les adresses IP. Les paramètres et la rotation sont documentés dans le guide.

Les contrôles ont couvert la présence des empreintes et les métriques figées de phase 3, la syntaxe JavaScript, les dépendances, les deux modèles, les erreurs et les alias. Les tests de corruption et d’indisponibilité utilisent des fichiers fictifs ou des pannes simulées. Les appels de classification HTTP et la lecture des fichiers joblib sont réels. Dans Chrome, un serveur isolé avec clé temporaire a permis d’autoriser Swagger et d’obtenir 200 sur une route protégée, de rendre ReDoc et de tester l’interface existante. L’assistant a restitué l’extrait V3 des CGV. Aucune génération réelle n’a été lancée.

- 22 tests conservés et 23 nouveaux tests, tous réussis.
- Coverage.py avec branches, 96 % pour les modules API et le prétraitement, hors entraînement et RAG. Sur tout src, la couverture mesurée est de 84 %. Le pipeline d’entraînement n’a pas été exécuté.
- L’avertissement Starlette du client de test a disparu dans l’environnement isolé avec httpx2 2.18.4. HTTPX 0.28.1 est conservé pour les appels réels. Le Python global reste inchangé.
- Le fichier Postman a été validé localement avec le schéma officiel des collections v2.1. Les routes et la variable de clé vide ont également été vérifiées. L’import dans l’application de bureau n’a pas été testé. Aucun compte Postman ni espace partagé n’est requis pour ce contrôle.

Le rate limiting est local au processus. Une clé partagée ne permet pas d’imputer une action à un opérateur particulier. Le service est destiné à localhost. Une exposition publique exigerait HTTPS, contrôle d’identité, protections en amont et quotas mutualisés. Le profil de déploiement conteneurisé viendra ultérieurement. Les fichiers du candidat ignorés par Git doivent être fournis séparément à un nouveau poste.

## Reproduire les contrôles

Exécuter à la racine avec les artefacts locaux et un environnement Python 3.14 isolé. Les scripts d’analyse et de graphiques nécessitent les dépendances de phase 2. Le contrôle de navigateur utilise Chrome installé localement. Les mesures régénèrent les fichiers JSON correspondants et peuvent varier avec la charge du Mac.

```bash
source .venv-api/bin/activate
python3 -m pip install -r requirements-api-dev.txt -r requirements-eda.txt
python3 -m pip check
python3 -m unittest discover -v
python3 -m coverage run --branch --source=src -m unittest discover -v
python3 -m coverage report
python3 -m coverage report --omit='src/train.py,src/rag.py'
node --check web/app.js
python3 scripts/run_phase3.py verify
python3 scripts/phase4_study.py
python3 scripts/benchmark_api.py
python3 scripts/phase4_figures.py
python3 scripts/export_api.py
python3 scripts/check_api_browser.py
```

[Étude des seuils et longueurs](phase4_study.json) · [Mesures détaillées](phase4_benchmark.json) · [Contrat OpenAPI](../docs/openapi.json) · [Procédure et exemples](../docs/API.md)
