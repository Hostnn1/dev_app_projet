# ReclaML · Classification de réclamations clients

**EMSI Casablanca** · 5ème année ingénieur IA et Data

**Réalisé par Walid Faddol** · Sujet 5

Développement et déploiement d’applications intelligentes

## Phase 2 — Analyse exploratoire, nettoyage et préparation

Une réclamation arrive sous forme de texte libre. Peut-on l’orienter vers une famille de produits financiers à partir de son seul récit en anglais ? Cette étude mesure d’abord quelles observations permettent réellement de poser cette question. Elle examine ensuite les conséquences du nettoyage et de la fusion des catégories sur le corpus disponible.

**Objectifs**

1. Recompter les lignes et décrire les champs de l’archive locale [Consumer Complaint Database](https://www.kaggle.com/datasets/selener/consumer-complaint-database).
2. Distinguer absence de texte, répétitions et conflits de cible, puis quantifier les pertes.
3. Reconstituer les huit familles et vérifier la séparation des textes avant tout apprentissage.

Les données sont lues en flux dans `rows.csv`. Le lecteur CSV traite une réclamation multiligne comme un seul enregistrement. Seuls les agrégats sortent du noyau. Aucun modèle n’est entraîné et aucune prédiction sur le test n’est calculée.

## 1. Source et reproductibilité

Le ZIP reste compressé. L’analyse lit le fichier de référence pour contrôler les résultats après calcul. Le module `scripts/eda_phase2.py` regroupe les compteurs en une passe et réutilise la fonction `clean` de l’application. Les index temporaires de déduplication restent en mémoire. L’empreinte SHA-256 du ZIP garantit qu’on analyse la même version de l’archive que celle enregistrée localement.

**Archive conforme** · Python 3.14.5 · scikit-learn 1.9.0 · empreinte du ZIP `a2ee5d14aae1dba483e70ae94a96af7f401a09fb1011028f44bc59a32138f453`

**1 282 355 lignes** hors en-tête · **18 colonnes** · **383 564 récits** disponibles (29,91 %) · **18 produits**.

À peine trois lignes sur dix offrent un récit au départ. Cette sélection peut favoriser certains produits ou profils de réclamation. L’unité de l’étude est le récit disponible et non le client. Plusieurs réclamations peuvent concerner une même personne.

## 2. Schéma et valeurs manquantes

Le CSV est lu comme du texte pour préserver les codes et les zéros initiaux. Les types ci-dessous sont les types métier. Les deux dates sont contrôlées au format mois/jour/année sur toutes les valeurs renseignées, et l’identifiant est contrôlé comme suite de chiffres. Les champs vides après retrait des espaces et le marqueur littéral `N/A` sont mesurés séparément. Une mention non applicable peut avoir un sens métier distinct d’un oubli de saisie.

| Champ | Type logique | Vides | % vides | N/A | % N/A | Indisponibles | % du total |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Date received | Date | 0 | 0,0000 % | 0 | 0,0000 % | 0 | 0,0000 % |
| Product | Catégorie | 0 | 0,0000 % | 0 | 0,0000 % | 0 | 0,0000 % |
| Sub-product | Catégorie | 235 166 | 18,3386 % | 0 | 0,0000 % | 235 166 | 18,3386 % |
| Issue | Catégorie | 0 | 0,0000 % | 0 | 0,0000 % | 0 | 0,0000 % |
| Sub-issue | Catégorie | 531 186 | 41,4227 % | 0 | 0,0000 % | 531 186 | 41,4227 % |
| Consumer complaint narrative | Texte libre | 898 791 | 70,0891 % | 0 | 0,0000 % | 898 791 | 70,0891 % |
| Company public response | Catégorie | 833 273 | 64,9799 % | 0 | 0,0000 % | 833 273 | 64,9799 % |
| Company | Catégorie | 0 | 0,0000 % | 0 | 0,0000 % | 0 | 0,0000 % |
| State | Code géographique | 19 400 | 1,5128 % | 0 | 0,0000 % | 19 400 | 1,5128 % |
| ZIP code | Code postal texte | 115 298 | 8,9911 % | 0 | 0,0000 % | 115 298 | 8,9911 % |
| Tags | Étiquettes | 1 106 712 | 86,3031 % | 0 | 0,0000 % | 1 106 712 | 86,3031 % |
| Consumer consent provided? | Catégorie | 29 534 | 2,3031 % | 562 167 | 43,8386 % | 591 701 | 46,1417 % |
| Submitted via | Catégorie | 0 | 0,0000 % | 0 | 0,0000 % | 0 | 0,0000 % |
| Date sent to company | Date | 0 | 0,0000 % | 0 | 0,0000 % | 0 | 0,0000 % |
| Company response to consumer | Catégorie | 7 | 0,0005 % | 0 | 0,0000 % | 7 | 0,0005 % |
| Timely response? | Binaire | 0 | 0,0000 % | 0 | 0,0000 % | 0 | 0,0000 % |
| Consumer disputed? | Binaire ou N/A | 0 | 0,0000 % | 513 854 | 40,0711 % | 513 854 | 40,0711 % |
| Complaint ID | Identifiant numérique | 0 | 0,0000 % | 0 | 0,0000 % | 0 | 0,0000 % |

![valeurs manquantes](figures/phase2/01_valeurs_manquantes.png)

**Lecture.** Le champ `Product` est toujours renseigné. La principale contrainte pour cette tâche est l’absence de 898 791 récits. Imputer un texte standard créerait de nombreux exemples artificiellement identiques sans signal permettant d’inférer le produit. Les lignes sans récit sont conservées pour décrire le fichier brut, puis écartées de la classification. Les champs auxiliaires incomplets ne motivent aucune suppression supplémentaire.

## 3. Des produits d’origine aux familles de routage

Le comptage brut sert à étudier la couverture du texte. La colonne « Avec récit » correspond au périmètre de `products` dans les résultats de référence. La couverture est la fraction de chaque produit disposant d’un récit. La correspondance est celle de `src/train.py`. Les justifications ci-dessous en expliquent la logique métier et les compromis.

| Produit original | Famille | Total | % brut | Avec récit | Couverture | Justification |
| --- | --- | --- | --- | --- | --- | --- |
| Mortgage | Prêt immobilier | 278 098 | 21,687 % | 52 987 | 19,05 % | Financement garanti par un bien immobilier. |
| Debt collection | Recouvrement | 244 873 | 19,096 % | 86 710 | 35,41 % | Activité de recouvrement, quel que soit le prêt initial. |
| Credit reporting, credit repair services, or other personal consumer reports | Dossier de crédit | 225 978 | 17,622 % | 92 378 | 40,88 % | Dossiers et correction des informations de crédit. |
| Credit reporting | Dossier de crédit | 140 432 | 10,951 % | 31 588 | 22,49 % | Même objet, signalement du crédit. |
| Credit card | Carte bancaire | 89 190 | 6,955 % | 18 838 | 21,12 % | Opérations et facturation sur carte de crédit. |
| Bank account or service | Compte bancaire | 86 206 | 6,722 % | 14 885 | 17,27 % | Gestion de compte et services bancaires associés. |
| Student loan | Prêt étudiant | 51 685 | 4,030 % | 21 810 | 42,20 % | Financement des études, circuit de traitement spécialisé. |
| Credit card or prepaid card | Carte bancaire | 47 653 | 3,716 % | 21 379 | 44,86 % | Libellé mixte, routage commun des cartes. |
| Checking or savings account | Compte bancaire | 40 641 | 3,169 % | 12 881 | 31,69 % | Compte courant et épargne relèvent de la tenue de compte. |
| Consumer Loan | Autres prêts | 31 605 | 2,465 % | 9 474 | 29,98 % | Crédit à la consommation hors immobilier et études. |
| Vehicle loan or lease | Autres prêts | 11 377 | 0,887 % | 5 745 | 50,50 % | Financement ou location automobile, famille résiduelle des prêts. |
| Money transfer, virtual currency, or money service | Transfert et monnaie virtuelle | 10 164 | 0,793 % | 5 466 | 53,78 % | Libellé mixte de mouvement de fonds et de services monétaires. |
| Payday loan, title loan, or personal loan | Autres prêts | 8 659 | 0,675 % | 4 421 | 51,06 % | Prêts personnels, sur salaire ou sur garantie. |
| Payday loan | Autres prêts | 5 544 | 0,432 % | 1 747 | 31,51 % | Crédit de courte durée sur salaire. |
| Money transfers | Transfert et monnaie virtuelle | 5 354 | 0,418 % | 1 497 | 27,96 % | Envoi et réception de fonds. |
| Prepaid card | Carte bancaire | 3 819 | 0,298 % | 1 450 | 37,97 % | Même support de paiement, malgré un mode de financement différent. |
| Other financial service | Exclu | 1 059 | 0,083 % | 292 | 27,57 % | Libellé résiduel sans rattachement univoque. |
| Virtual currency | Transfert et monnaie virtuelle | 18 | 0,001 % | 16 | 88,89 % | Actifs virtuels inclus dans le libellé monétaire mixte. |

![produits](figures/phase2/02_produits.png)

**La composition change avec la disponibilité du récit.** Le crédit immobilier domine le fichier complet avec 278 098 lignes, mais seuls 52 987 récits sont disponibles. Le libellé élargi du dossier de crédit arrive en tête des récits avec 92 378 textes. La fréquence brute ne décrit donc pas la population d’apprentissage.

Dix-sept libellés alimentent huit familles. Sur les 1 059 lignes « Other financial service », 767 sont déjà sans récit et 292 sont écartées à cette étape. Leur attribution forcée introduirait une cible arbitraire. Aucun mécanisme de routage de cette catégorie résiduelle n’est appris. En exploitation, elle nécessiterait une orientation humaine.

Les familles harmonisent des libellés de granularité différente. Elles perdent des distinctions utiles, notamment entre carte prépayée et carte de crédit, ou entre financement automobile et prêt sur salaire. Les 16 récits de « Virtual currency » sur 18 lignes ne suffisent pas à caractériser seuls toute la famille des transferts.

## 4. Longueur et normalisation

Un mot brut désigne ici un segment délimité par des espaces ou autres caractères blancs. Les caractères incluent espaces et ponctuation. Après normalisation, les mots sont les jetons séparés par un espace. Les quantiles sont calculés sur les populations complètes avec interpolation linéaire. Le 95ᵉ centile (P95) donne une borne supérieure pour environ 95 % des observations.

| Population | Unité | N | Moyenne | Min | Q1 | Médiane | Q3 | P95 | P99 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Récits bruts | Mots | 383 564 | 196,8 | 1 | 71 | 136 | 249 | 587 | 899 | 6 314 |
| Récits bruts | Caractères | 383 564 | 1 082,0 | 5 | 393 | 744 | 1 363 | 3 225 | 5 012 | 31 735 |

Parmi les récits renseignés après retrait des espaces extérieurs, **51** ont moins de 15 caractères et **2 398** dépassent 6 000 caractères (0,63 %).

![longueurs](figures/phase2/03_longueurs.png)

**Interprétation.** La moyenne de 196,8 mots dépasse la médiane de 136. Les récits longs tirent la moyenne vers le haut. Les bornes de validation de l’API (15 à 6 000 caractères avant nettoyage) ne recouvrent pas toute la distribution historique. Le filtre de préparation impose seulement un minimum après nettoyage. Cet écart est à documenter pour la démonstration, sans tronquer le corpus de référence.

### Effet des règles de `src/preprocess.py`

1. La mise en minuscules réduit les variantes typographiques et la dispersion du vocabulaire.
2. Les liens commençant par HTTP ou HTTPS et les blocs non blancs contenant un `@` entre deux segments sont remplacés par un espace. Ces éléments souvent rares peuvent favoriser la mémorisation. La règle ne détecte ni tous les liens ni exclusivement des courriels.
3. L’extraction `[a-z]{2,}` conserve des suites de deux lettres ASCII ou plus. Elle segmente aux signes de ponctuation, chiffres, apostrophes et lettres accentuées. Elle réduit le bruit typographique mais peut perdre des montants, des négations contractées ou des acronymes courts.
4. Les jetons composés uniquement de « x » sont retirés pour réduire l’influence des masques. Un mot qui contient aussi d’autres lettres reste admissible. Les jetons sont réunis avec un espace unique pour rendre la comparaison reproductible.
5. Le seuil de 15 caractères nettoyés limite les entrées pauvres en contexte. Ce seuil heuristique peut rejeter un message concis et pertinent. Ces règles ne garantissent aucune anonymisation complète.

**Exemple fictif** · `XXXX My CARD charged $90! demo@example.org https://example.org` → `my card charged`

| Motif indicatif avant nettoyage | Récits | % des récits rattachables |
| --- | --- | --- |
| Lien HTTP(S) | 15 | 0,004 % |
| Motif de courriel | 177 | 0,046 % |
| Groupe isolé de deux X ou plus | 325 341 | 84,885 % |

| Population | Unité | N | Moyenne | Min | Q1 | Médiane | Q3 | P95 | P99 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Avant | Mots | 383 272 | 196,8 | 1 | 71 | 136 | 249 | 587 | 899 | 6 314 |
| Avant | Caractères | 383 272 | 1 081,9 | 5 | 393 | 744 | 1 363 | 3 225 | 5 012,29 | 31 735 |
| Après | Mots | 383 272 | 168,4 | 0 | 60 | 116 | 214 | 503 | 772 | 5 534 |
| Après | Caractères | 383 272 | 952,3 | 0 | 342 | 652 | 1 205 | 2 850 | 4 403 | 29 161 |
| Admissibles | Mots | 358 785 | 173,9 | 2 | 64 | 121 | 221 | 513 | 790 | 5 534 |
| Admissibles | Caractères | 358 785 | 982,4 | 15 | 360 | 682 | 1 243 | 2 906 | 4 485,16 | 29 161 |

![normalisation](figures/phase2/04_normalisation.png)

Les motifs peuvent coexister dans un même récit. Les groupes de X sont particulièrement fréquents. À population constante, la médiane passe de 136 à 116 mots et de 744 à 652 caractères. La médiane finale de 121 mots s’observe sur une population différente après les exclusions. L’écart entre 116 et 121 tient donc à la sélection des textes.

## 5. Répétitions, contradictions et bilan du filtrage

On distingue les doublons de lignes des répétitions de texte. Pour les lignes et récits bruts, la comparaison repose sur des empreintes SHA-256 en mémoire avec risque de collision négligeable. Pour le texte normalisé, on compare les chaînes elles-mêmes. Dans un groupe de taille *k*, on compte *k − 1* répétitions. Un conflit désigne une clé textuelle associée à plusieurs familles, quelle que soit sa fréquence.

| Clé de comparaison sur le fichier complet | Répétitions au-delà de la première |
| --- | --- |
| Ligne complète | 0 |
| Identifiant seul | 0 |
| Ligne sans identifiant | 19 318 |

| Périmètre | Textes distincts | Groupes répétés | Répétitions | Multi-produits | Lignes concernées | Multi-familles | Lignes concernées |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Brut non vide | 366 945 | 9 785 | 16 619 | 164 | 1 728 | 147 | 1 646 |
| Brut filtré | 366 568 | 9 773 | 16 601 | 162 | 1 723 | 145 | 1 641 |
| Normalisé filtré | 359 013 | 13 374 | 24 156 | 265 | 2 754 | 228 | 2 364 |

À périmètre constant, la normalisation produit **7 555 répétitions supplémentaires**.

**Lecture des périmètres.** Les 19 318 répétitions sans identifiant peuvent notamment correspondre à des fiches pauvres en information. Les supprimer indistinctement risquerait de confondre des événements distincts. Sur les récits bruts non vides, 164 textes portent plusieurs produits. La première ligne du tableau traite le produit exclu comme un groupe à part pour cette comparaison uniquement.

Les deux dernières lignes utilisent exactement les mêmes observations, rattachables et longues d’au moins 15 caractères après nettoyage. Le nombre de textes associés à plusieurs familles passe de 145 à 228. La normalisation efface parfois une différence informative. Sur les 265 textes normalisés multi-produits, 37 ont néanmoins une seule famille grâce au regroupement.

**Décision de référence.** Une seule occurrence est conservée par texte cohérent pour éviter la surpondération et la présence d’un même texte dans deux ensembles. Si les familles divergent, toutes les occurrences sont écartées. Un vote majoritaire risquerait de transformer la répétition en vérité terrain. Les 228 groupes conflictuels couvrent 2 364 lignes initiales, dont 2 136 répétitions déjà décomptées. Il reste donc 228 représentants à retirer. Ce choix peut écarter des cas réellement ambigus.

| Critère atteint | Retirés à cette étape | Restants | % du fichier |
| --- | --- | --- | --- |
| Fichier brut | 0 | 1 282 355 | 100,00 % |
| Récit renseigné | 898 791 | 383 564 | 29,91 % |
| Produit rattachable | 292 | 383 272 | 29,89 % |
| Au moins 15 caractères | 103 | 383 169 | 29,88 % |
| Texte unique | 24 156 | 359 013 | 28,00 % |
| Famille non contradictoire | 228 | 358 785 | 27,98 % |

![filtrage](figures/phase2/05_filtrage.png)

Le corpus contient finalement 358 785 textes distincts à cible unique, soit 27,98 % des lignes initiales et 93,54 % des récits renseignés. La plus forte perte survient avant toute normalisation, du fait de l’absence de texte. Les étapes suivantes sont appliquées dans l’ordre du programme de préparation pour ne jamais retirer deux fois la même ligne.

## 6. Déséquilibre des huit familles

La comparaison avant et après filtrage distingue la fusion des libellés des pertes liées au seuil, aux répétitions et aux contradictions. Le rapport de déséquilibre est le quotient de l’effectif maximal par l’effectif minimal. Il ne dépend que des deux extrêmes.

| Famille | Avec récit | Admissibles | Écart | Taux de perte | Part finale |
| --- | --- | --- | --- | --- | --- |
| Dossier de crédit | 123 966 | 103 959 | 20 007 | 16,14 % | 28,98 % |
| Recouvrement | 86 710 | 83 298 | 3 412 | 3,93 % | 23,22 % |
| Prêt immobilier | 52 987 | 52 893 | 94 | 0,18 % | 14,74 % |
| Carte bancaire | 41 667 | 41 088 | 579 | 1,39 % | 11,45 % |
| Compte bancaire | 27 766 | 27 674 | 92 | 0,33 % | 7,71 % |
| Prêt étudiant | 21 810 | 21 721 | 89 | 0,41 % | 6,05 % |
| Autres prêts | 21 387 | 21 187 | 200 | 0,94 % | 5,91 % |
| Transfert et monnaie virtuelle | 6 979 | 6 965 | 14 | 0,20 % | 1,94 % |

| Périmètre | Rapport max / min |
| --- | --- |
| 18 produits bruts | 15 449,89 |
| 18 produits avec récit | 5 773,62 |
| 8 familles avant filtrage des textes | 17,76 |
| 8 familles admissibles | 14,93 |

![familles](figures/phase2/06_familles.png)

**Dossier de crédit et Recouvrement** totalisent 187 257 textes sur 358 785. La première famille est près de 15 fois plus fréquente que les transferts. La perte est particulièrement élevée pour les dossiers de crédit. Une mesure globale comme l’exactitude peut donc masquer les erreurs sur les petites familles. Le F1 macro accorde le même poids à chaque classe. La stratification conserve le déséquilibre relatif, sans suréchantillonnage ni duplication.

## 7. Préparer les ensembles sans fuite d’information

**Entrée X** · `Consumer complaint narrative` est le seul champ qui représente les propos disponibles lors de la saisie. **Cible y** · `Product`, traduit par la table des familles, décrit le service vers lequel orienter la réclamation. Cette tâche ne prédit ni le bien-fondé de la plainte ni sa résolution.

| Champ écarté de X | Risque pour le routage |
|---|---|
| Product, Sub-product | Révélation directe de la cible ou de sa hiérarchie. |
| Issue, Sub-issue | Taxonomie du problème susceptible d’encoder un tri déjà effectué. |
| Company | Raccourci par spécialisation du fournisseur, fragile face aux nouveaux acteurs. |
| Réponses, respect du délai, contestation, date d’envoi | Informations souvent postérieures au dépôt, indisponibles à la prédiction. |
| Date de réception | Disponible mais susceptible de refléter les changements de nomenclature plutôt que le contenu. |
| Identifiant, localisation, canal, consentement et tags | Risques de mémorisation ou de corrélations indirectes, inutiles au scénario textuel. |

Le nettoyage est une règle fixe appliquée avant le découpage. Dédupliquer globalement protège contre les copies exactes. La suppression des conflits consulte cependant les étiquettes du corpus entier et définit une population particulièrement cohérente. Une évaluation prospective devrait tenir compte des ambiguïtés réelles. Toute transformation qui apprend un vocabulaire ou des poids doit ensuite être ajustée sur l’entraînement seul.

### 7.1 Tirage stratifié et contrôle indépendant

La limite de 120 000 borne le coût du traitement local. C’est un compromis de calcul, sans démonstration qu’il s’agit de la taille optimale. Une graine fixe rend le tirage reproductible à données, ordre et versions identiques. La valeur 42 n’a aucune propriété statistique particulière.

**Graine 42** · 120 000 textes tirés (33,45 %) · 238 785 hors échantillon. Écart maximal de part par famille entre corpus et tirage : **0,00039 point de pourcentage**.

| Famille | Admissibles | Échantillon | Entraînement | Validation | Test |
| --- | --- | --- | --- | --- | --- |
| Dossier de crédit | 103 959 | 34 770 | 24 339 | 5 216 | 5 215 |
| Recouvrement | 83 298 | 27 860 | 19 502 | 4 179 | 4 179 |
| Prêt immobilier | 52 893 | 17 691 | 12 384 | 2 653 | 2 654 |
| Carte bancaire | 41 088 | 13 742 | 9 619 | 2 061 | 2 062 |
| Compte bancaire | 27 674 | 9 256 | 6 479 | 1 389 | 1 388 |
| Prêt étudiant | 21 721 | 7 265 | 5 086 | 1 089 | 1 090 |
| Autres prêts | 21 187 | 7 086 | 4 960 | 1 063 | 1 063 |
| Transfert et monnaie virtuelle | 6 965 | 2 330 | 1 631 | 350 | 349 |
| Total | 358 785 | 120 000 | 84 000 | 18 000 | 18 000 |

Le premier découpage garde 70 % pour l’entraînement. La moitié des 30 % restants sert à la validation, l’autre au test. Les arrondis à l’unité expliquent les petits écarts par famille. La validation servira à comparer les configurations. Le test reste réservé au bilan final.

| Ensemble A | Ensemble B | Indices communs | Textes communs |
| --- | --- | --- | --- |
| train | validation | 0 | 0 |
| train | test | 0 | 0 |
| validation | test | 0 | 0 |

![partitions](figures/phase2/07_partitions.png)

**Portée du contrôle.** Les trois intersections sont vides pour les indices et les textes normalisés. Ce test ne détecte pas les paraphrases, les modèles de courrier légèrement modifiés ou plusieurs demandes d’une même personne. Le découpage aléatoire ne mesure pas la généralisation à une période future.

### 7.2 Rapprochement avec la référence de phase 1

Une seconde lecture appelle uniquement `dataset()` de `src/train.py`. Elle permet de comparer les 120 000 couples texte et famille dans l’ordre. Le programme d’entraînement n’est jamais lancé. Le fichier `reports/results.json` fournit les agrégats historiques. Il ne contient pas la liste des textes utilisés lors de l’entraînement initial.

| Compteur | Recalculé | Référence | Écart |
| --- | --- | --- | --- |
| total | 1 282 355 | 1 282 355 | 0 |
| empty | 898 791 | 898 791 | 0 |
| duplicates | 24 156 | 24 156 | 0 |
| short | 103 | 103 | 0 |
| excluded | 292 | 292 | 0 |
| conflicts | 228 | 228 | 0 |
| eligible | 358 785 | 358 785 | 0 |

**Concordance vérifiée** · 18 effectifs avec récit, correspondance des familles, graine, taille du tirage, 24 effectifs par famille et partition, et égalité ordonnée de l’échantillon avec la fonction actuelle.

Aucun écart sur les compteurs comparables. Les totaux bruts par produit sont supérieurs aux effectifs de `products` car le code de référence compte après suppression des récits vides. L’identité historique de chaque ligne de partition ne peut pas être certifiée par des totaux seuls.

## Conclusion générale

Sur 1 282 355 enregistrements, 383 564 possèdent un récit et 358 785 restent admissibles. Le principal risque de représentativité est la disponibilité inégale des textes selon le produit. La normalisation réduit le bruit mais augmente les collisions. La gestion des contradictions et la fusion en huit familles rendent la cible plus cohérente au prix d’une perte de détail.

Pour la soutenance, trois chiffres résument l’expérience : **120 000 textes tirés**, **huit familles** et **zéro texte normalisé partagé entre les ensembles reconstruits**. Le déséquilibre et les limites du découpage aléatoire devront accompagner l’interprétation de toute performance future. Aucune décision sur le modèle n’a été prise à partir du test.

## Reproduire cette analyse

Depuis la racine de ReclaML avec Python 3.14 et l’archive originale disponible localement, utiliser un environnement isolé.

```bash
python3.14 -m venv .venv-eda
.venv-eda/bin/python -m pip install -r requirements-eda.txt
.venv-eda/bin/python scripts/run_eda.py
.venv-eda/bin/python -m jupyter lab notebooks/01_EDA_Preprocessing.ipynb
```

Le [notebook exécuté](../notebooks/01_EDA_Preprocessing.ipynb) contient les calculs et leurs sorties. Le [module de lecture](../scripts/eda_phase2.py) effectue le profilage. Le script de reproduction reconstruit ce document et les sept PNG à 300 ppp. Les données brutes ne sont ni extraites ni copiées dans les livrables.
