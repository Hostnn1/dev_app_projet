# ReclaML · Phase 7 — MLOps et reproductibilité locale

**EMSI Casablanca · 5ème année ingénieur IA et Data · Walid Faddol**
Développement et déploiement d’applications intelligentes · Sujet 5

[Installation](../docs/MLOPS.md) · [MLflow](../docs/MLFLOW.md) · [DVC](../docs/DVC.md) · [Notebook exécuté](../notebooks/04_MLOps_MLflow_DVC.ipynb) · [Preuves](phase7_verification.json) · [Catalogue](mlflow_runs.csv)

## Résultat principal

Sur le même Mac, la restauration indépendante a récupéré les 26 fichiers attendus depuis le stockage DVC. Leurs tailles et empreintes SHA-256 sont conformes. Une reproduction séparée de l’apprentissage logistique a fourni les mêmes probabilités sur les 18 000 observations de validation. Cette égalité concerne l’environnement, les données et les paramètres contrôlés ici. Le nouvel objet sérialisé a une empreinte différente et reste hors du registre des versions approuvées.

## Architecture et périmètre

![Architecture locale](figures/phase7/01_architecture.png)

L’application continue à servir la version `32df0cd2539f` sur 127.0.0.1, port 8000. MLflow 3.19.0 utilise le port 5001, SQLite et un répertoire local d’artefacts. DVC 3.68.0 et MLflow fonctionnent sous Python 3.11.18. Les modèles scikit-learn 1.9.0 sont chargés exclusivement par Python 3.14.5 dans `.venv-api`. La séparation évite une désérialisation avec scikit-learn 1.9.1 installé dans l’environnement de suivi. Les 150 dépendances verrouillées de ce dernier sont destinées au Mac arm64 testé.

![Relations entre les espaces de stockage](figures/phase7/02_stockage.png)

Git conserve le code, les documents, les jeux d’évaluation synthétiques et les pointeurs. DVC maintient les objets volumineux par contenu. MLflow relie les résultats, les paramètres et les deux paquets exécutables aux runs. Le [manifeste](artifacts_manifest.json) porte sur 103 ressources de la référence `e72a2e1`. Les poids Ollama restent dans Ollama. Les empreintes des modèles et des documents assurent leur identification. Aucun texte de réclamation du corpus ni secret applicatif n’est nécessaire au suivi.

## Du code aux indicateurs

![DAG extrait de DVC](figures/phase7/03_dag.png)

Trois entrées DVC alimentent cinq étapes. `dataset` vérifie l’archive, `classification` contrôle les artefacts approuvés et les expériences, `partitions` reconstitue les ensembles et recalcule les métriques de validation. En parallèle, `documents` vérifie les sources, les annotations et les résultats archivés du RAG. `metrics` joint les deux branches dans [un export agrégé](ops/metrics.json). Le graphe provient de `dvc dag --dot`. Le [verrou](../dvc.lock) a été obtenu après exécution des étapes. Les sorties de contrôle sont de petits fichiers JSON suivis dans Git. Un second `dvc repro` ne refait pas d’apprentissage. L’entraînement isolé est une action distincte et volontaire.

## Catalogue MLflow

| Expérience | Runs | Provenance |
|---|---:|---|
| ReclaML_01_Baseline | 3 | Résultats historiques de phase 1 |
| ReclaML_02_Model_Comparison | 16 | Modèles et variantes de phase 3 |
| ReclaML_03_Optimization | 15 | Trois familles, cinq configurations chacune, trois scores de plis par configuration |
| ReclaML_04_API_Benchmark | 14 | Deux modèles, sept scénarios HTTP chacun |
| ReclaML_05_RAG_Evaluation | 4 | Trois recherches et une évaluation du pipeline complet |
| ReclaML_06_Reproduction | 1 | Restauration et ajustement réel isolé de phase 7 |

Les 52 imports historiques sont distincts du run de reproduction. Les quatre passages successifs ont ajouté 52, 0, 1 et 0 runs. Le contrôle des identités repose sur la sérialisation canonique du contenu et des empreintes. L’heure d’import ne modifie pas cette identité. Le script contrôle le statut, les tags, les paramètres, les métriques et les pièces jointes. Les dates de campagne inconnues restent absentes. La durée affichée par MLflow pendant un import ne mesure pas l’apprentissage d’origine.

| Point d’entrée | Identifiant dans la base locale |
|---|---|
| SGD historique | `3550b904f20b4a0f806e9c40dfe329be` |
| LogisticRegression-CV | `565d93a0609e4fb39c75f365ffc52cb3` |
| Recherche sémantique | `9be71d0e7d2841d290aeacd4f6a93a2d` |
| Génération documentaire | `9061bb9ce7354f4ba766c45408bc235d` |
| Reproduction isolée | `57a0783946d249a4971297b705791a48` |

### Classification et optimisation

![Comparaison des modèles](figures/phase7/04_classification.png)

La comparaison porte sur les mêmes 18 000 observations de validation. Le F1 macro donne le même poids aux huit catégories. La règle majoritaire atteint 28,98 % d’accuracy et seulement 5,62 % de F1 macro. Les métriques par classe et le support permettent d’étudier ce déséquilibre dans chaque run de phase 3.

| Modèle approuvé | Accuracy validation | F1 macro validation | Accuracy test historique | F1 macro test historique |
|---|---:|---:|---:|---:|
| SGD-log | 84,38 % | 81,45 % | 84,03 % | 81,68 % |
| LogisticRegression-CV | 84,87 % | 82,11 % | 84,47 % | 82,05 % |

![Effet des réglages](figures/phase7/05_optimisation.png)

La logistique optimisée et SGD-CV sont séparés d’environ 0,11 point de F1 macro en validation. L’écart est faible et aucune significativité statistique n’est déduite. Les 45 ajustements archivés sont des plis de recherche. Aucun nouveau choix selon le test historique, déjà consulté, ni nouvelle grille n’a été effectué. Le [comparatif complet](model_comparison.csv) et les fichiers `evaluation.json` des runs permettent de reprendre les chiffres sans les arrondis de présentation.

Le benchmark HTTP de phase 4 couvre 14 × 120 requêtes synthétiques après échauffement, soit 1 680 mesures sans erreur observée. Les percentiles, la mémoire, le chargement et les dimensions des entrées sont associés à chaque scénario. Ces observations sur localhost incluent le coût HTTP et dépendent du matériel. Elles ne permettent pas d’estimer la capacité d’un service public concurrent.

### Assistant documentaire

![Comparaison des recherches](figures/phase7/06_rag.png)

La validation et le test comportent chacun 40 questions différentes. Sur le test, les indicateurs de classement utilisent 26 questions documentées. L’abstention est mesurée sur les 14 autres.

| Moteur | Hit@1 | Hit@2 | Hit@3 | Recall@3 | MRR | Sources exactes | Rejets corrects | Recherche moyenne |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TF-IDF | 73,08 % | 80,77 % | 80,77 % | 80,77 % | 0,804 | 15/26 | 7/14 | 0,15 ms |
| BGE-M3 | 96,15 % | 100 % | 100 % | 100 % | 0,981 | 22/26 | 11/14 | 37,22 ms |
| Hybride | 100 % | 100 % | 100 % | 100 % | 1,000 | 24/26 | 11/14 | 38,15 ms |

Le classement hybride atteint davantage de premiers résultats pertinents sur cet échantillon. Le moteur sémantique reste celui choisi en validation. Avec 36 passages, 1 024 dimensions, top 3 et seuil de 0,60, les 40 décisions finales du système sémantique se répartissent entre 17 générations acceptées, 9 extraits et 14 abstentions. Les 33 décisions documentaires correctes associent 22 jeux de sources exacts et 11 abstentions attendues. Les 82,50 % mesurent cette décision. Trois réponses injustifiées subsistent. La conformité des 30 citations sur 30 ne garantit pas la fidélité du contenu généré. Voir la [revue assistée par IA](phase6_review.csv), sans note humaine.

La génération Qwen2.5 3B et les contrôles ont pris en moyenne 965,80 ms par tentative dans la campagne historique. Les deux appels HTTP de référence ont duré 2 074,32 ms à froid et 787,62 ms à chaud. Ces appels isolés ne constituent pas une distribution de latences. Seuls les contrôles d’intégration ont sollicité Ollama en phase 7. La campagne complète reste celle de phase 6.

## Versions et contrôle d’inférence

![Cycle de vie des versions](figures/phase7/07_cycle.png)

Dans `ReclaML_Classifier`, la version 1 porte l’alias `baseline` et correspond à SGD-log, avec 17 523 variables. La version 2 porte l’alias `champion` et correspond à LogisticRegression-CV, avec 90 000 variables. Le changement d’un alias ne modifie pas la configuration de FastAPI. La [procédure de promotion](../docs/MLFLOW.md) sépare la décision scientifique, le contrôle technique et le changement applicatif.

Les deux modèles ont été rechargés via leurs alias PyFunc. Chacun a reçu 17 textes fictifs couvrant les huit catégories et un cas de nettoyage. Les trois premiers rangs, les scores, les versions et les décisions de relecture concordent avec les artefacts d’origine. L’écart maximal absolu observé sur les scores est nul. La signature comprend une colonne de texte et huit colonnes de sortie. Les paquets contiennent les modules de prétraitement et le worker. Une nouvelle instance Python par lot implique un surcoût pour cette méthode de vérification.

## Restauration et réentraînement isolés

![Synthèse de la restauration](figures/phase7/08_restauration.png)

- **Restauration.** Un clone temporaire sans cache DVC, complété par l’index Git de travail, a récupéré 184 119 866 octets de ZIP, 1 286 850 octets de modèle historique et 52 602 493 octets pour les 24 fichiers de phase 3. Total de 238 009 209 octets. Les objets du stockage local occupent 231 322 308 octets logiques, avec mutualisation de contenus identiques. Les fichiers restaurés sont indépendants des originaux. Les deux environnements Python sont réutilisés par liens et MLflow est consulté en lecture seule. Le modèle retenu a renvoyé « Prêt immobilier » sur un exemple synthétique, avec un score indicatif de 0,996804.
- **Reproduction des métriques.** Graine 42, échantillon stratifié de 120 000, partitions 84 000 / 18 000 / 18 000. Le recalcul sur validation avec le modèle approuvé retrouve les six indicateurs archivés, sans écart. Le test n’est pas réévalué.
- **Reproduction d’apprentissage.** Un ajustement unique dans la copie a pris 29,15 s, vectorisation incluse. TF-IDF utilise des uni- et bigrammes, `min_df=3`, `max_df=1.0`, au plus 90 000 variables, TF sous-linéaire et norme L2. La régression logistique utilise C = 2, lbfgs, 300 itérations maximales, sans pondération de classes. Les six écarts sont nuls en validation, avec zéro étiquette différente et zéro écart maximal de probabilité.
- **Identité numérique et binaire.** Le vocabulaire, les IDF, les coefficients et les constantes sont identiques. L’inspection des attributs a repéré une différence de `_stop_words_id`, un identifiant interne du vectoriseur. Le SHA-256 du nouvel objet commence par `5c5b3db26f55`. Il reste séparé du candidat approuvé `32df0cd2539f`.
- **Chronologie.** La [preuve initiale](phase7_restoration.json) conserve l’identifiant de l’arbre Git utilisé avant le commit final et les 52 runs consultés au moment de l’essai. L’import de cette preuve a ensuite porté le total à 53. Le contrôle de restauration sans apprentissage utilise le catalogue complet.

## Vérifications et limites

| Contrôle | Résultat |
|---|---|
| Non-régression | 60 tests Python, 21 JavaScript et 5 intégrations Ollama réussis |
| MLOps | 12 tests de provenance, de cohérence et d’intégration, incluant un vrai pull isolé |
| Application | Route ready, classification, Swagger, ReDoc et génération réelle avec la section V3 |
| Navigateur | Parcours de l’interface aux six largeurs et deux thèmes, assistant et consultation MLflow dans Chrome |
| Notebook | 41 cellules dont 20 de code, zéro erreur, huit figures intégrées |
| Dépendances | pip check sans conflit dans les deux environnements |
| Intégrité | 103 ressources contrôlées, y compris les trois premiers notebooks |

Les motifs d’exclusion initiaux masquaient deux pointeurs dans le graphe. Les exclusions portent désormais sur les données et les binaires en laissant visibles les trois pointeurs. La première simulation DVC demandait des sorties intermédiaires encore inexistantes. L’inspection préalable du graphe et des commandes a été suivie d’une exécution réelle et du contrôle des sorties.

L’interface des versions MLflow peut annoncer zéro champ et le wrapper émet un avertissement sur l’inférence automatique de types. La signature explicite est consultable dans `signature.json` et contrôlée au rechargement. L’exécution locale du noyau Jupyter a signalé un transport TCP sans chiffrement. Garder ces services sur la boucle locale. SQLite et le stockage sur le même disque limitent la résilience. Une restauration sur une autre machine et un déploiement partagé restent à valider séparément.

## Parcours de soutenance

1. Ouvrir [les expériences](screenshots/phase7/01_experiences.png), puis [les 16 runs](screenshots/phase7/02_classification.png). Montrer [la comparaison](screenshots/phase7/03_comparaison.png).
2. Relier [les métriques](screenshots/phase7/04_metriques.png), [les hyperparamètres](screenshots/phase7/05_parametres.png) et [les artefacts](screenshots/phase7/06_artefacts.png) du candidat.
3. Passer au [registre](screenshots/phase7/07_registre.png) et à [la version champion](screenshots/phase7/08_champion.png). Exécuter le contrôle de parité.
4. Ouvrir [les moteurs documentaires](screenshots/phase7/09_recherches.png), [le moteur sélectionné](screenshots/phase7/10_semantique.png) puis [la génération](screenshots/phase7/11_generation.png).
5. Afficher le graphe DVC et les métriques. Lancer la restauration isolée sans apprentissage. Conclure en distinguant l’intégrité du fichier restauré et l’équivalence des prédictions après réentraînement.

Les [commandes de démonstration](../docs/MLOPS.md) ne nécessitent aucune publication. Les huit graphiques sont exportés à 300 DPI. Les onze captures proviennent du serveur MLflow local.
