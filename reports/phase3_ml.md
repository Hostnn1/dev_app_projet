# ReclaML — Classification de réclamations clients

**EMSI Casablanca** · 5ème année ingénieur IA et Data

**Développement et déploiement d’applications intelligentes** · Sujet 5

**Réalisé par Walid Faddol**

## Phase 3 — Machine Learning et évaluation

### 1. Introduction

À partir d’un récit en anglais, ReclaML oriente une demande vers l’une de huit familles de produits financiers. Une erreur de routage peut entraîner une nouvelle lecture par un autre service. Le choix du classifieur doit donc considérer les demandes rares et la fiabilité des trois suggestions affichées par l’API.

### 2. Objectifs

- Reconstituer les partitions historiques et vérifier le périmètre d’apprentissage du vocabulaire.
- Comparer six algorithmes à représentation identique puis isoler l’effet de la pondération.
- Choisir les réglages par validation croisée interne. Fixer le candidat sur la validation de 18 000 textes.
- Mesurer une seule fois le candidat figé sur le test historique, expliquer ses erreurs et documenter les limites de la décision.

**Mode de lecture.** Le notebook vérifie et analyse les résultats sauvegardés. Les entraînements coûteux sont exécutés par `scripts/run_phase3.py`. Réexécuter ce document ne relance ni l’optimisation ni la prédiction du test. Les cellules utilisent uniquement des agrégats, des modèles locaux vérifiés et des exemples inventés.

### 3. Importation des bibliothèques

Le noyau utilise Python 3.14 et scikit-learn 1.9.0. Les chemins fonctionnent depuis la racine de ReclaML ou le répertoire du notebook.

### 4. Chargement des données

La source est le ZIP local de [Consumer Complaint Database](https://www.kaggle.com/datasets/selener/consumer-complaint-database). Le calcul appelle `src.train.dataset()`, qui lit le CSV en flux. Les données restent locales. Le fichier de résultats contient les métriques de chaque expérience. Le manifeste séparé identifie la décision prise avant le test.

| Environnement | Version |
| --- | --- |
| Python | 3.14.5 |
| numpy | 2.4.6 |
| scipy | 1.18.0 |
| scikit-learn | 1.9.0 |
| joblib | 1.5.3 |
| threadpoolctl | 3.6.0 |
| matplotlib | 3.11.0 |
| seaborn | 0.13.2 |
| pandas | 3.0.3 |
| nbclient | 0.11.0 |
| nbformat | 5.10.4 |

| Fichier historique vérifié | SHA-256 |
| --- | --- |
| data/raw/complaints.zip | `a2ee5d14aae1dba483e70ae94a96af7f401a09fb1011028f44bc59a32138f453` |
| models/classifier.joblib | `c59f63846f98526afd1951d7364e4979876e8a95132047fb3b9660423b1ae924` |
| reports/results.json | `156149a0e399f5079d17a93c2cdfb9ab435e80ab06876078f10684b7d2469f15` |

### 5. Prétraitement

`Consumer complaint narrative` est la seule entrée. `Product` définit la cible regroupée. Les champs `Issue`, entreprise et réponse pourraient révéler la catégorie ou une information future. Le nettoyage commun à l’apprentissage et à l’API retire liens HTTP(S), blocs de type courriel, masques de X et caractères hors des suites de lettres ASCII d’au moins deux positions. Cela simplifie le vocabulaire tout en perdant certains montants et nuances.

| Étape | Effectif |
| --- | --- |
| total | 1 282 355 |
| empty | 898 791 |
| excluded | 292 |
| short | 103 |
| duplicates | 24 156 |
| conflicts | 228 |
| eligible | 358 785 |

La phase 2 a montré que 70,09 % des lignes ne possèdent aucun récit et que leur disponibilité dépend du produit. L’exclusion des 228 groupes contradictoires consulte les étiquettes du corpus avant séparation. C’est une limite de sélection de population. Elle peut faciliter la tâche par rapport à un flux futur incluant des cas ambigus.

### 6. Séparation des données

Le tirage stratifié retient 120 000 textes parmi 358 785. La graine 42 est appliquée au tirage, au partage 70/30 puis à la division en deux parts égales des 30 % restants. L’empreinte agrège dans l’ordre chaque paire [texte nettoyé, famille] encodée en JSON compact UTF-8 et terminée par un saut de ligne. Aucune empreinte individuelle n’est exportée.

| Partition | N | SHA-256 agrégé |
| --- | --- | --- |
| train | 84 000 | `f521fecc49b86611652bd5cb0011063656d54c8ec79748f4ec4bec18a367a616` |
| validation | 18 000 | `d75b4182881da82e76b81a103cc769e0f402c6aa4e2c286a419c2529b5b5e6c5` |
| test | 18 000 | `1535badc9cb191e27a3c042b61040cd86dc79fadef14ce2c7c7cbb5828143eaa` |

| Famille | Entraînement | Validation | Test |
| --- | --- | --- | --- |
| Autres prêts | 4 960 | 1 063 | 1 063 |
| Carte bancaire | 9 619 | 2 061 | 2 062 |
| Compte bancaire | 6 479 | 1 389 | 1 388 |
| Dossier de crédit | 24 339 | 5 216 | 5 215 |
| Prêt immobilier | 12 384 | 2 653 | 2 654 |
| Prêt étudiant | 5 086 | 1 089 | 1 090 |
| Recouvrement | 19 502 | 4 179 | 4 179 |
| Transfert et monnaie virtuelle | 1 631 | 350 | 349 |

Les intersections entraînement–validation, entraînement–test et validation–test sont vides sur les chaînes nettoyées. Les contrôles ne détectent pas les paraphrases, les dossiers apparentés ou un changement de distribution dans le temps. Les empreintes permettent désormais de comparer un futur découpage à cette reconstruction. La version initiale ne conservait que les effectifs.

### 7. Feature Engineering

Le **sac de mots** (Bag of Words) attribue une colonne à chaque terme et compte ses occurrences. La ligne représente un document. Les unigrammes ignorent l’ordre des mots. Un bigramme comme *credit card* conserve une relation adjacente. Les groupes de deux mots enrichissent la description mais multiplient les termes rares et le coût de calcul.

| Séquence du premier exemple fictif | Compte |
| --- | --- |
| card | 2,000 |
| payment | 1,000 |
| card card | 1,000 |
| card payment | 1,000 |

Le premier document comporte deux occurrences de « card » et une seule de « card payment ». Un bigramme est une caractéristique distincte. La présence des deux mots dans un autre ordre ne suffit pas à l’activer.

### 8. Vectorisation TF-IDF

Pour un terme $t$ de compte $c$ dans un texte $d$, le TF brut vaut $c$. Avec `sublinear_tf=True`, il vaut $1+\ln(c)$ si $c>0$, et zéro sinon. Cela réduit le poids d’une répétition. Sur $N$ documents d’entraînement, $df(t)$ compte les documents contenant le terme. L’IDF lissé de scikit-learn est

$$\mathrm{IDF}(t)=\ln\left(\frac{1+N}{1+df(t)}\right)+1.$$

Le poids $w_{d,t}=\mathrm{TF}(t,d)\mathrm{IDF}(t)$ est ensuite normalisé par la norme euclidienne du vecteur de chaque document non vide. Un terme fréquent dans presque tous les documents reçoit moins de poids relatif.

- `min_df=4` élimine les termes présents dans moins de quatre documents du jeu d’ajustement.
- `max_df=1.0` autorise les termes présents dans tous les documents. Une valeur plus faible écarterait les plus omniprésents.
- `max_features` fixe un plafond selon la fréquence cumulée du vocabulaire admissible. Le nombre de colonnes peut rester inférieur à ce plafond.
- Les matrices creuses CSR stockent les valeurs non nulles, leurs colonnes et les débuts de lignes. Aucun grand tableau documents × termes n’est densifié.

| Terme fictif | Poids TF-IDF normalisé |
| --- | --- |
| card | 0,861 |
| payment | 0,509 |

**Matrice commune** · 84 000 × 17 523 · 7 561 412 valeurs non nulles · densité 0,51 % · 86,85 Mio en CSR contre 10,97 Gio théoriques en float64 dense.

Le code historique applique `fit_transform(train)` puis `transform(val)` et `transform(test)`. Le vocabulaire et tous les poids IDF du modèle sauvegardé coïncident exactement avec le réajustement sur les seuls 84 000 textes. Aucun indice de fuite par le TF-IDF n’a été détecté. Pour les plis internes, le vectoriseur est la première étape d’un pipeline cloné à chaque ajustement.

**Expérience contrôlée.** On garde le même SGD standard et les mêmes partitions en faisant varier le vocabulaire.

| Ordre | Plafond | Colonnes | Ajust. TF-IDF (s) | Transf. val. (s) | F1 macro val. | Taille (Mio) |
| --- | --- | --- | --- | --- | --- | --- |
| [1, 1] | 45 000 | 17 523 | 2,27 | 0,50 | 81,45 % | 1,23 |
| [1, 1] | 10 000 | 10 000 | 2,28 | 0,50 | 81,52 % | 0,71 |
| [1, 2] | 45 000 | 45 000 | 8,09 | 1,20 | 81,43 % | 3,19 |
| [1, 2] | 90 000 | 90 000 | 8,10 | 1,26 | 81,30 % | 6,38 |

Un plafond de 10 000 unigrammes conserve ici un F1 proche de la référence avec un fichier plus léger. Le seul ajout des bigrammes ne relève pas le F1 macro du SGD à α constant. Un gain sur un profil combiné ne permet donc pas de l’attribuer aux seuls bigrammes.

### 9. Présentation des algorithmes

| Algorithme | Principe et intérêt pour les textes | Limite | Réglages initiaux |
|---|---|---|---|
| DummyClassifier | Prédit toujours la famille majoritaire. Donne un repère minimal. | Ignore entièrement les mots. | most_frequent |
| MultinomialNB | Combine des fréquences pondérées par classe. Rapide et adapté aux valeurs positives. | Indépendance conditionnelle approximative, TF-IDF fractionnaire plutôt que comptes entiers. | α = 0,1 |
| ComplementNB | Utilise les statistiques des autres classes pour différencier une famille. | Dépend du lissage et des termes partagés. | α = 0,1, norm = False |
| LogisticRegression | Apprend des scores linéaires multinomiaux transformés en probabilités par softmax. | L’optimisation conjointe peut coûter cher et les relations non linéaires restent hors modèle. | C = 1, L2, lbfgs, 300 itérations max. |
| SGDClassifier | Met à jour les coefficients sur des exemples successifs. Efficace sur grandes matrices creuses. | Sensibilité à α et à l’ordre des exemples. Combinaison un contre tous. | log_loss, α = 0,00001, L2, tol = 0,0001, 60 époques max. |
| LinearSVC | Cherche des séparations linéaires à grande marge dans un espace de grande dimension. | Marges sans interprétation probabiliste directe. Calibration à prévoir pour l’API. | C = 1, L2, squared_hinge, 5 000 itérations max. |

### 10. Entraînement des modèles

Les six ajustements initiaux partagent exactement la même matrice. Les temps du classifieur excluent vectorisation, sérialisation et calcul des métriques. L’inférence mesure `predict` sur le lot de validation vectorisé après un passage de chauffe, puis la médiane de cinq passages. Ce chronométrage ne mesure pas la latence HTTP. La taille inclut vectoriseur et classifieur compressés avec joblib au niveau 3.

| Modèle | Ajustement (s) | Lot (ms) | Taille (Mio) |
| --- | --- | --- | --- |
| Dummy | 0,015 | 0,035 | 0,198 |
| MultinomialNB | 0,048 | 4,744 | 1,687 |
| ComplementNB | 0,045 | 4,666 | 2,073 |
| LogisticRegression | 6,220 | 4,719 | 1,227 |
| SGD | 2,918 | 4,739 | 1,227 |
| LinearSVC | 6,837 | 4,709 | 1,231 |

![entrainement](figures/phase3/03_entrainement.png)

Les deux méthodes bayésiennes nécessitent moins de 0,05 seconde chacune pour l’ajustement hors vectorisation sur cette machine. Les méthodes linéaires itératives coûtent davantage. Les temps absolus dépendent notamment de la charge du Mac.

![inference](figures/phase3/04_inference.png)

Les modèles exploitant le texte ont des temps de prédiction par lot proches sur ce vocabulaire. Le modèle majoritaire évite le calcul lexical. Le coût de transformation des documents bruts est ici bien supérieur à celui du produit matriciel du classifieur.

### 11. Comparaison des performances

L’exactitude est la fraction de prédictions correctes. La précision d’une famille mesure la part correcte des alertes émises pour celle-ci, le rappel la part de ses dossiers retrouvés. Le F1 est leur moyenne harmonique. Une division indéfinie donne zéro. Le **F1 macro** moyenne les huit F1 à poids égaux. Le F1 pondéré donne plus de poids aux familles fréquentes. En classification multiclasse à étiquette unique, la balanced accuracy est le rappel macro.

| Modèle | Exactitude | Préc. macro | Rappel macro / BA | F1 macro | F1 pondéré |
| --- | --- | --- | --- | --- | --- |
| Dummy | 28,98 % | 3,62 % | 12,50 % | 5,62 % | 13,02 % |
| MultinomialNB | 80,18 % | 81,34 % | 74,05 % | 76,71 % | 79,89 % |
| ComplementNB | 79,92 % | 78,97 % | 74,46 % | 75,79 % | 79,54 % |
| LogisticRegression | 84,33 % | 83,65 % | 80,19 % | 81,68 % | 84,23 % |
| SGD | 84,38 % | 83,87 % | 79,71 % | 81,45 % | 84,25 % |
| LinearSVC | 83,86 % | 82,52 % | 80,53 % | 81,43 % | 83,78 % |

![accuracy](figures/phase3/01_accuracy.png)

Le SGD standard obtient la meilleure exactitude initiale, de peu devant la régression logistique. Le repère majoritaire classe correctement près de 29 % des récits sans jamais reconnaître sept familles.

![f1 macro](figures/phase3/02_f1_macro.png)

L’ordre des deux premiers s’inverse avec le critère principal. La régression logistique atteint 81,68 % en validation, contre 81,45 % pour le SGD historique reproduit. Cet écart descriptif ne démontre pas à lui seul une supériorité statistique.

### 12. Gestion du déséquilibre

La famille la plus représentée compte 14,93 fois plus de récits admissibles que la moins fréquente. Avec `balanced`, la classe $k$ reçoit le poids $n/(8n_k)$ calculé sur les seules données d’ajustement. On modifie donc la contribution des erreurs. On évite SMOTE pour conserver la structure creuse et ne pas interpoler des documents artificiels sans équivalent linguistique évident.

| Modèle | Exactitude | Préc. macro | Rappel macro / BA | F1 macro | F1 pondéré |
| --- | --- | --- | --- | --- | --- |
| LogisticRegression | 84,33 % | 83,65 % | 80,19 % | 81,68 % | 84,23 % |
| LogisticRegression-balanced | 83,03 % | 78,36 % | 83,53 % | 80,55 % | 83,21 % |
| SGD | 84,38 % | 83,87 % | 79,71 % | 81,45 % | 84,25 % |
| SGD-balanced | 84,02 % | 80,35 % | 83,33 % | 81,73 % | 84,08 % |
| LinearSVC | 83,86 % | 82,52 % | 80,53 % | 81,43 % | 83,78 % |
| LinearSVC-balanced | 83,48 % | 79,55 % | 82,09 % | 80,73 % | 83,54 % |

| Modèle | Famille | Précision | Rappel | F1 | Support |
| --- | --- | --- | --- | --- | --- |
| LogisticRegression | Autres prêts | 78,84 % | 67,64 % | 72,81 % | 1 063 |
| LogisticRegression | Transfert et monnaie virtuelle | 81,58 % | 62,00 % | 70,45 % | 350 |
| LogisticRegression | Prêt étudiant | 89,17 % | 84,66 % | 86,86 % | 1 089 |
| LogisticRegression-balanced | Autres prêts | 60,14 % | 79,49 % | 68,48 % | 1 063 |
| LogisticRegression-balanced | Transfert et monnaie virtuelle | 62,31 % | 80,29 % | 70,16 % | 350 |
| LogisticRegression-balanced | Prêt étudiant | 82,38 % | 90,17 % | 86,10 % | 1 089 |
| SGD | Autres prêts | 79,75 % | 65,95 % | 72,19 % | 1 063 |
| SGD | Transfert et monnaie virtuelle | 82,21 % | 59,43 % | 68,99 % | 350 |
| SGD | Prêt étudiant | 89,40 % | 84,39 % | 86,82 % | 1 089 |
| SGD-balanced | Autres prêts | 67,53 % | 75,92 % | 71,48 % | 1 063 |
| SGD-balanced | Transfert et monnaie virtuelle | 68,34 % | 77,71 % | 72,73 % | 350 |
| SGD-balanced | Prêt étudiant | 84,65 % | 89,62 % | 87,07 % | 1 089 |
| LinearSVC | Autres prêts | 75,93 % | 67,07 % | 71,23 % | 1 063 |
| LinearSVC | Transfert et monnaie virtuelle | 79,21 % | 68,57 % | 73,51 % | 350 |
| LinearSVC | Prêt étudiant | 86,68 % | 84,85 % | 85,75 % | 1 089 |
| LinearSVC-balanced | Autres prêts | 65,52 % | 73,66 % | 69,35 % | 1 063 |
| LinearSVC-balanced | Transfert et monnaie virtuelle | 68,18 % | 72,86 % | 70,44 % | 350 |
| LinearSVC-balanced | Prêt étudiant | 83,06 % | 88,71 % | 85,79 % | 1 089 |

![minoritaires](figures/phase3/09_minoritaires.png)

Pour le SGD, le rappel des transferts passe de 59,43 % à 77,71 % et leur F1 de 68,99 % à 72,73 %. Sur les autres prêts, le rappel augmente mais le F1 recule, car la précision se dégrade. Pour la régression logistique et LinearSVC, la pondération améliore le rappel macro tout en réduisant le F1 macro. Le choix dépend du coût des faux positifs et des faux négatifs. Chaque panneau utilise sa propre échelle de couleur.

### 13. Optimisation des hyperparamètres

Les trois meilleures familles distinctes sur la représentation commune sont retenues, avec leur meilleure pondération initiale. Pour chacune, `GridSearchCV` évalue cinq profils prédéfinis sur exactement les mêmes trois plis stratifiés et mélangés, graine 42. Chaque ajustement repart des textes de 56 000 exemples et évalue les 28 000 restants. Les 18 000 exemples de validation et les 18 000 du test restent hors de la recherche.

Les profils couplés limitent le budget à 45 ajustements internes. Une valeur élevée de C réduit la pénalisation. Un α élevé la renforce pour SGD. Le profil compact étudie notamment Elastic Net pour SGD et L1 avec résolution primale pour LinearSVC. Les profils logistiques utilisent la régularisation L2. Trois processus au maximum travaillent en parallèle, avec un fil de calcul interne par processus.

| Famille | Profil | Ordre | Max. | min_df | TF | α ou C | Pénalité | Poids | F1 par pli (%) | Moyenne | Écart-type (pt) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SGD | 1 | [1, 1] | 45 000 | 4 | log | 1e-05 | l2 | standard | 81,23 / 81,29 / 81,25 | 81,26 % | 0,023 |
| SGD | 2 | [1, 1] | 45 000 | 4 | log | 1e-05 | l2 | balanced | 81,31 / 80,74 / 81,17 | 81,07 % | 0,243 |
| SGD | 3 | [1, 1] | 12 000 | 6 | brut | 2e-05 | elasticnet | standard | 79,85 / 80,26 / 79,72 | 79,94 % | 0,233 |
| SGD | 4 | [1, 2] | 45 000 | 4 | log | 5e-06 | l2 | standard | 81,65 / 81,46 / 81,48 | 81,53 % | 0,084 |
| SGD | 5 ★ | [1, 2] | 90 000 | 3 | log | 5e-06 | l2 | standard | 81,67 / 81,50 / 81,50 | 81,56 % | 0,081 |
| LogisticRegression | 1 | [1, 1] | 45 000 | 4 | log | 1.0 | l2 | standard | 81,16 / 81,05 / 81,29 | 81,17 % | 0,098 |
| LogisticRegression | 2 | [1, 1] | 45 000 | 4 | log | 1.0 | l2 | balanced | 80,41 / 79,89 / 80,11 | 80,14 % | 0,210 |
| LogisticRegression | 3 | [1, 1] | 12 000 | 6 | brut | 0.5 | l2 | standard | 79,82 / 80,13 / 79,61 | 79,85 % | 0,215 |
| LogisticRegression | 4 | [1, 2] | 45 000 | 4 | log | 1.0 | l2 | standard | 81,12 / 80,71 / 80,99 | 80,94 % | 0,168 |
| LogisticRegression | 5 ★ | [1, 2] | 90 000 | 3 | log | 2.0 | l2 | standard | 81,75 / 81,17 / 81,50 | 81,47 % | 0,239 |
| LinearSVC | 1 | [1, 1] | 45 000 | 4 | log | 1.0 | l2 | standard | 80,34 / 80,56 / 80,37 | 80,42 % | 0,096 |
| LinearSVC | 2 | [1, 1] | 45 000 | 4 | log | 1.0 | l2 | balanced | 79,83 / 79,69 / 79,77 | 79,76 % | 0,055 |
| LinearSVC | 3 | [1, 1] | 12 000 | 6 | brut | 0.5 | l1 | standard | 80,30 / 80,81 / 80,65 | 80,59 % | 0,210 |
| LinearSVC | 4 ★ | [1, 2] | 45 000 | 4 | log | 1.0 | l2 | standard | 81,07 / 81,07 / 80,79 | 80,98 % | 0,132 |
| LinearSVC | 5 | [1, 2] | 90 000 | 3 | log | 2.0 | l2 | standard | 80,66 / 80,85 / 80,61 | 80,71 % | 0,104 |

L’étoile indique le F1 macro moyen maximal dans chaque famille. L’écart-type décrit la variabilité des trois plis. Il ne représente pas un intervalle de confiance. Les meilleurs profils sont réajustés sur les 84 000 textes d’entraînement avant comparaison sur validation.

| Modèle | Exactitude | Préc. macro | Rappel macro / BA | F1 macro | F1 pondéré |
| --- | --- | --- | --- | --- | --- |
| SGD-CV | 84,81 % | 84,51 % | 80,16 % | 82,00 % | 84,68 % |
| LogisticRegression-CV | 84,87 % | 84,33 % | 80,44 % | 82,11 % | 84,76 % |
| LinearSVC-CV | 84,25 % | 83,15 % | 80,52 % | 81,68 % | 84,15 % |

| Famille | Avant | Après | Variation (pt) | Recherche (s) | Ajust. final (s) | Lot (ms) | Mio |
| --- | --- | --- | --- | --- | --- | --- | --- |
| SGD | 81,73 % | 82,00 % | +0,27 | 45,86 | 5,36 | 12,55 | 6,38 |
| LogisticRegression | 81,68 % | 82,11 % | +0,43 | 59,80 | 20,43 | 12,10 | 6,38 |
| LinearSVC | 81,43 % | 81,68 % | +0,25 | 76,27 | 11,52 | 11,21 | 3,19 |

![optimisation](figures/phase3/08_optimisation.png)

La régression logistique progresse le plus des trois familles en validation. Son profil associe les unigrammes et bigrammes, 90 000 variables au maximum, `min_df=3`, TF sous-linéaire et C = 2. Le profil gagnant du SGD retient α = 0,000005. Le SVC préfère le plafond de 45 000. Plusieurs paramètres changent simultanément, ce qui limite l’interprétation causale des gains.

### 14. Choix du modèle final

**Compatibilité des scores.** Les marges de LinearSVC définissent un classement. Pour obtenir des probabilités, `CalibratedClassifierCV` apprend des sigmoïdes sur les marges hors pli de trois pipelines indépendants ajustés uniquement dans l’entraînement. Avec `ensemble=False`, un seul pipeline est ensuite réajusté sur les 84 000 textes. Pour l’export en deux objets, le TF-IDF est séparé du SVC calibré. L’équivalence numérique avec les probabilités du pipeline complet est contrôlée sur les 18 000 exemples de validation à une tolérance absolue de $10^{-12}$.

**Fiabilité.** On compare la log-loss multiclasse et l’ECE du meilleur score. Cette dernière moyenne les écarts absolus entre confiance moyenne et fréquence des succès dans dix intervalles de largeur 0,1, pondérés par leurs effectifs. Les deux mesures sont à minimiser. L’ECE dépend des bornes retenues et ne garantit pas la calibration de chaque classe.

| Candidat | F1 macro | F1 moyen des 3 familles | ECE | Log-loss | Mio | Lot (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| SGD | 81,45 % | 76,00 % | 7,28 % | 0,5137 | 1,23 | 4,74 |
| SGD-balanced | 81,73 % | 77,09 % | 7,81 % | 0,5374 | 1,23 | 4,77 |
| SGD-CV | 82,00 % | 76,79 % | 7,12 % | 0,4989 | 6,38 | 12,55 |
| LinearSVC-cal | 81,92 % | 77,66 % | 3,57 % | 0,5095 | 5,83 | 12,42 |
| LogisticRegression-CV | 82,11 % | 76,82 % | 4,22 % | 0,4875 | 6,38 | 12,10 |

![calibration](figures/phase3/11_calibration.png)

Le SVC calibré présente la plus petite ECE de cette sélection et un bon F1 moyen sur les trois familles surveillées. La régression logistique optimisée obtient le meilleur F1 macro et une log-loss inférieure. Son ECE de 4,22 % reste imparfaite. Les scores sont indicatifs. La calibration du SVC a nécessité environ 64 s, vectorisations internes comprises.

**Règle de décision définie avant le test.** On retient le F1 macro de validation maximal parmi les modèles fournissant des scores compatibles, sans avertissement lors du réajustement final. En cas d’égalité, le F1 des familles minoritaires puis la taille et le temps départagent les candidats. Pour recommander une évolution, on exige un gain d’au moins 0,20 point, une borne basse strictement positive du bootstrap apparié et une baisse moyenne du F1 des trois familles ciblées limitée à 0,50 point. Ce sont des seuils opérationnels choisis pour cette étude.

Le bootstrap tire avec remise 18 000 triplets (vérité, candidat, référence) à partir de leur distribution empirique de validation. Les deux modèles voient ainsi les mêmes tirages. L’intervalle percentile à 95 % est exploratoire. Il ne corrige ni les essais multiples, ni la sélection sur ce même ensemble, ni la dépendance possible entre dossiers.

**Décision enregistrée avant le test** · LogisticRegression-CV · 2026-12-29T23:40:55.099520+00:00 (UTC). Gain F1 macro de +0,66 point. Intervalle exploratoire sur 2000 tirages, graine 42 : [+0,22 ; +1,13] points. Variation moyenne sur les trois familles ciblées : +0,82 point.

Les trois conditions sont réunies. Le passage de 1,23 à 6,38 Mio reste raisonnable pour la démonstration locale. Le coût augmente, notamment pour vectoriser un lot de validation en 1,32 s contre 0,50 s auparavant. La régression logistique conserve la simplicité d’un modèle linéaire à huit sorties avec `predict_proba` natif. Le candidat est recommandé pour une future intégration contrôlée. Aucun remplacement automatique n’est effectué.

### 15. Évaluation finale

**Limite centrale.** Le jeu de test historique a déjà été consulté dans la version initiale. L’évaluation suivante est une comparaison interne sur un test réutilisé. Elle ne constitue pas une validation externe indépendante. Aucun paramètre ni choix de modèle n’est revu après consultation. Le candidat a été entraîné uniquement sur les 84 000 observations pour conserver la comparaison historique.

| Métrique au test | SGD historique | LogisticRegression-CV | Écart (pt) |
| --- | --- | --- | --- |
| Exactitude | 84,03 % | 84,47 % | +0,44 |
| Précision macro | 83,84 % | 84,38 % | +0,53 |
| Rappel macro / BA | 80,08 % | 80,34 % | +0,26 |
| F1 macro | 81,68 % | 82,05 % | +0,37 |
| F1 pondéré | 83,92 % | 84,36 % | +0,45 |

| Famille | Précision | Rappel | F1 | Support | Δ F1 (pt) |
| --- | --- | --- | --- | --- | --- |
| Autres prêts | 77,39 % | 63,12 % | 69,53 % | 1 063 | -0,64 |
| Carte bancaire | 80,73 % | 82,10 % | 81,41 % | 2 062 | +1,24 |
| Compte bancaire | 81,43 % | 83,72 % | 82,56 % | 1 388 | +1,03 |
| Dossier de crédit | 84,87 % | 85,87 % | 85,37 % | 5 215 | +0,56 |
| Prêt immobilier | 91,18 % | 93,48 % | 92,32 % | 2 654 | -0,20 |
| Prêt étudiant | 90,69 % | 84,04 % | 87,24 % | 1 090 | -0,07 |
| Recouvrement | 82,44 % | 85,62 % | 84,00 % | 4 179 | +0,55 |
| Transfert et monnaie virtuelle | 86,26 % | 64,76 % | 73,98 % | 349 | +0,51 |
| macro avg | 84,38 % | 80,34 % | 82,05 % | 18 000 | +0,37 |
| weighted avg | 84,44 % | 84,47 % | 84,36 % | 18 000 | +0,45 |

![scores classes](figures/phase3/07_scores_classes.png)

Le candidat classe correctement 15 205 textes sur 18 000. Le gain global de 80 bonnes réponses masque une évolution inégale. Le F1 augmente pour cinq familles et diminue pour les autres prêts, les prêts immobiliers et les prêts étudiants. Le F1 des transferts progresse légèrement malgré un rappel un peu plus faible. Le faible support de 349 rend cette estimation sensible à quelques dossiers.

### 16. Matrices de confusion

Chaque ligne représente une famille réelle et chaque colonne une prédiction. La diagonale recense les décisions correctes. Le terme « Transfert » inclut les monnaies virtuelles.

![confusion brute](figures/phase3/05_confusion_brute.png)

La confusion la plus fréquente concerne les dossiers de crédit et le recouvrement. Les 360 erreurs dans un sens et 330 dans l’autre représentent près du quart des 2 795 erreurs.

![confusion normalisee](figures/phase3/06_confusion_normalisee.png)

Rapportée à la taille de chaque famille, la difficulté principale change. Les 73 transferts orientés vers un compte bancaire représentent 20,92 % des transferts. Les 360 dossiers de crédit orientés vers le recouvrement représentent 6,90 % de leur famille. Une matrice brute rend la charge opérationnelle visible, la version normalisée montre le risque par famille.

### 17. Analyse des erreurs

Une réclamation peut mentionner un impayé, son recouvrement et sa présence dans un dossier de crédit. Les mots décrivant une transaction sont aussi partagés entre virements et comptes. Le regroupement des autres prêts juxtapose automobile, crédit personnel et prêts sur salaire. Cela peut rendre les frontières hétérogènes. Ce sont des hypothèses explicatives à partir des agrégats.

La représentation TF-IDF exploite les proximités de deux mots mais ne représente pas directement les dépendances lointaines, la chronologie ou la négation. La suppression des montants et des identifiants réduit des signaux distinctifs. Le déséquilibre limite aussi le nombre de situations minoritaires apprises.

| Famille réelle | Prédiction | Erreurs | Part de la famille réelle |
| --- | --- | --- | --- |
| Dossier de crédit | Recouvrement | 360 | 6,90 % |
| Recouvrement | Dossier de crédit | 330 | 7,90 % |
| Dossier de crédit | Carte bancaire | 148 | 2,84 % |
| Autres prêts | Recouvrement | 143 | 13,45 % |
| Carte bancaire | Dossier de crédit | 142 | 6,89 % |
| Autres prêts | Dossier de crédit | 141 | 13,26 % |
| Carte bancaire | Recouvrement | 98 | 4,75 % |
| Carte bancaire | Compte bancaire | 96 | 4,66 % |

Les erreurs sur les cartes et comptes vont dans les deux sens. Une même opération peut être imputée au moyen de paiement ou au compte. Les données agrégées ne permettent pas de trancher le motif exact d’une erreur individuelle.

**Vérifications fictives.** Pour chaque famille, une demande courte et une version développée ont été préparées à l’avance. Le code compare les premiers choix obtenus. Ces scénarios sont volontairement explicites et ne constituent pas une mesure de performance sur des textes réels.

**Cas fictif court** · My auto loan was rejected.

**Version développée** · My auto loan was rejected. The car dealer submitted my financing application twice and the vehicle lender refused to correct the installment contract. I contacted support three times over the past month. Each time I was asked to provide the same documents. I have already sent them and would like a written explanation of the error and a clear date for resolution.

| Famille attendue | 1er choix court | Score court | 1er choix long | Score long |
| --- | --- | --- | --- | --- |
| Autres prêts | Autres prêts | 92,93 % | Autres prêts | 90,35 % |
| Carte bancaire | Carte bancaire | 98,42 % | Carte bancaire | 91,62 % |
| Compte bancaire | Compte bancaire | 87,77 % | Compte bancaire | 97,89 % |
| Dossier de crédit | Dossier de crédit | 98,56 % | Dossier de crédit | 91,96 % |
| Prêt immobilier | Prêt immobilier | 99,68 % | Prêt immobilier | 99,70 % |
| Prêt étudiant | Prêt étudiant | 97,15 % | Prêt étudiant | 94,21 % |
| Recouvrement | Recouvrement | 99,83 % | Recouvrement | 99,03 % |
| Transfert et monnaie virtuelle | Transfert et monnaie virtuelle | 96,36 % | Transfert et monnaie virtuelle | 97,86 % |

Les 16 premiers choix sont conformes aux attentes sur cette série fictive. Ajouter du contexte ne renforce pas systématiquement le score. Les demandes explicites n’éprouvent ni la robustesse à des formulations ambiguës ni la généralisation à une autre langue.

### 18. Explicabilité

Dans le modèle logistique, le score linéaire d’une classe $k$ est $b_k+\sum_j w_{kj}x_j$. Les probabilités résultent d’un softmax sur les huit scores. Un coefficient positif augmente ce score linéaire quand la composante TF-IDF associée augmente. La décision dépend aussi des autres classes et des autres termes.

Pour préserver la confidentialité, les termes sont choisis uniquement dans une liste fermée de mots métier génériques définie dans `scripts/run_phase3.py`. Les cinq coefficients positifs les plus élevés par famille **dans ce lexique** sont affichés. Cette vue partielle écarte les noms propres et les séquences de texte libre.

![termes](figures/phase3/10_termes.png)

« mortgage » distingue nettement le prêt immobilier. « loan » intervient dans plusieurs familles, tout comme « credit » dans les cartes et dossiers de crédit. Ces recouvrements sont cohérents avec les difficultés observées. Une association n’est ni une causalité ni une explication complète d’un dossier individuel.

### 19. Sauvegarde du modèle candidat

Le fichier local `models/experiments/phase3/candidate.joblib` contient le couple (vectoriseur, classifieur). Le répertoire d’expériences est exclu de Git. Le programme vérifie l’intégrité avant rechargement et compare les probabilités et le top 3 sur les scénarios fictifs. Une empreinte prouve ici la correspondance avec un manifeste local de confiance. Il ne faut jamais charger un joblib de provenance inconnue.

**Rechargement contrôlé** · 8 familles, 16 top 3 et poids du lexique vérifiés.

**SHA-256 du candidat** · `32df0cd2539f0efe79e0c4df3bdecf1b233dd85c9d21e75869cb4ffb010f82bf`

| Étape de la campagne | Durée mesurée (s) |
| --- | --- |
| Comparaisons initiales et vocabulaire | 92,34 |
| Recherche, réajustements, calibration et sélection | 342,93 |
| Relecture et évaluation finale | 25,14 |

Les durées incluent les relectures de données correspondantes. Le traitement du test seul a nécessité environ 1,37 s pour la vectorisation et 14,34 ms pour les probabilités du lot. La taille et la vitesse des artefacts sont documentées dans `reports/model_comparison.csv`. Les métriques détaillées, configurations, trois empreintes de paires de plis et avertissements par réajustement figurent dans `reports/phase3_results.json`.

**Incident de calcul.** Joblib a signalé l’arrêt de processus de travail pendant les recherches. La cause précise n’a pas été établie. Les recherches avec propagation des erreurs ont terminé et les 45 scores attendus sont finis, avec des moyennes recalculées et un rang vérifié pour chaque profil retenu.

### 20. Conclusion générale

Le choix repose sur la validation. La régression logistique avec unigrammes et bigrammes obtient 82,11 % de F1 macro en validation. Sur le test historique, son F1 macro atteint 82,05 % et son exactitude 84,47 %. Les gains sur le test sont modestes. L’intervalle exploratoire de validation ne permet pas d’affirmer un gain garanti sur une population nouvelle.

Le candidat est recommandé pour un essai contrôlé ultérieur avec surveillance des rappels minoritaires, de la calibration et de la latence complète. Le service conserve le SGD initial. Il reste à évaluer la généralisation temporelle sur de nouvelles données autorisées, notamment les dossiers ambigus et les récits excédant la limite de 6 000 caractères de l’API.

### Reproduction locale

Depuis la racine du projet avec les fichiers de référence présents, `python3 scripts/run_phase3.py verify` vérifie la campagne locale complète. `python3 scripts/render_phase3.py` exécute le notebook et régénère le rapport et les figures sans refaire les entraînements. Les versions utilisées sont déclarées dans `requirements-ml.txt` et ses inclusions.

Pour reproduire les entraînements dans une **nouvelle copie isolée** issue du commit de phase 2 avec les scripts et le notebook de phase 3, fournir le ZIP et le modèle de référence vérifiés. Ne pas y copier le répertoire d’expériences, le manifeste de décision ou les résultats de la campagne terminée. La commande `all` refuse de relancer une recherche dans une campagne figée.

```bash
python3.14 -m venv .venv-ml
.venv-ml/bin/python -m pip install -r requirements-ml.txt
.venv-ml/bin/python scripts/run_phase3.py all
.venv-ml/bin/python scripts/run_phase3.py verify
```

Les chronométrages et les empreintes binaires peuvent varier avec les versions et le matériel. Les empreintes de partitions, les paramètres et les métriques doivent être comparés séparément. Les interprétations éditoriales décrivent la campagne enregistrée et doivent être relues pour une autre campagne.
