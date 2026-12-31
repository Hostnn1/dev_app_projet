# ReclaML — Phase 6 · Assistant documentaire RAG

**EMSI Casablanca · 5ème année ingénieur IA et Data**
Développement et déploiement d’applications intelligentes · Sujet 5
Réalisé par Walid Faddol · 30 décembre 2026

[Soutenance et questions](rag.md) · [Mode d’emploi](../docs/RAG.md) · [Notebook exécuté](../notebooks/03_RAG_Assistant_Evaluation.ipynb) · [Comparaison CSV](rag_comparison.csv) · [Sélection](phase6_selection.json) · [Test et réponses](phase6_results.json) · [Revue qualitative](phase6_review.csv)

## Résultat principal

Le service local retrouve des règles de l’entreprise fictive Noria Démo et produit des synthèses françaises sourcées. Sur 40 demandes de test, le système affiche **17 générations Qwen**, **9 extraits originaux** et **14 abstentions**. Sur les 26 demandes documentées, 22 obtiennent exactement les références prévues. Sur les 14 autres, 11 sont refusées à juste titre. Les 30 citations renvoient à des passages existants. La revue assistée de la formulation et de son appui documentaire relève des réserves sur 7 des 17 synthèses. Cette distinction est essentielle pour la soutenance.

## Point de départ et périmètre

Le dépôt propre au commit `e14786d` contenait l’interface de phase 5, l’API protégée et 13 rubriques. Avant les modifications, les 45 tests Python et 16 tests JavaScript passaient. Le contrôle HTTP obtenait un extrait. L’ancien moteur reposait sur le recouvrement de termes et un seuil lexical, avec des titres renforcés et un raccourci tarifaire sur « prix » et « Plus ». Les quatre formulations de développement sur le double débit, l’arrêt d’un forfait, le suivi et le délai d’une plainte ne restituaient aucune source. Une question sur la livraison d’une carte Plus remontait V1, le prix d’un abonnement.

La génération précédente dépendait d’une variable d’environnement du processus vérifiée directement dans le module. Le navigateur attendait 20 secondes et la sonde 10, contre 45 pour le générateur. Le nouveau chargement centralisé inclut le fichier privé de configuration et des budgets adaptés à chaque étape. L’interface conserve sa structure, ses thèmes et son historique en mémoire. Le classifieur anglais ne transmet aucun récit au générateur. Aucun réentraînement et aucune modification des résultats scientifiques antérieurs.

## Architecture et base documentaire

![Chaîne de traitement](figures/phase6/01_architecture.png)

Le serveur authentifie et valide une question, sépare les intentions explicites, classe les sources et vérifie la pertinence avant de préparer le contexte. La génération est facultative sur chaque requête. En cas d’incertitude le système peut demander une précision. L’affichage d’un extrait de secours suppose qu’une règle ait déjà été sélectionnée.

| Corpus | Avant | Maintenant | SHA-256 du document |
|---|---:|---:|---|
| [FAQ.md](../knowledge/FAQ.md) | 7 | 22 | `da85153fd091e500bf5fe393b2200e4ea2a9ef7ba0bc38d83508bee7076be20a` |
| [CGV.md](../knowledge/CGV.md) | 6 | 14 | `432fef4c5dd97e73052c80e36b93232a25dd8017b091615edbcdc0b59134a15d` |

![Volume par document](figures/phase6/02_documents.png)

Les questions pratiques dominent le corpus. Les 13 références historiques restent présentes. Les nouvelles rubriques couvrent notamment accès, carte, compte, prêts, transferts, justificatifs, rectification, confidentialité, retrait, notifications et reprise de dossier. V3 maintient le remboursement dans les **7 jours ouvrés après approbation écrite**. Les délais de F4 concernent l’accusé de réception et la première réponse.

![Distribution des tailles de passages](figures/phase6/03_tailles.png)

Les 36 corps contiennent entre 112 et 193 caractères. Une règle par passage conserve les conditions et exceptions à proximité du fait. La stratégie de secours au-delà de 850 caractères est testée avec des données fictives. Le corpus actuel ne permet pas d’en estimer l’incidence sur la pertinence. Chaque fragment contient un identifiant, une provenance, une section, un titre, le texte original et une empreinte du document.

La matrice normalisée de 36 × 1 024 valeurs float32 représente 144 Kio de données numériques. L’indexation initiale a pris 720,11 ms, la relecture du cache 28,48 ms sur deux appels distincts. La signature `b058d471636de84f1999f431da13c96dabc90e947cc4366c6f076d06af98adbf` dépend du corpus, du découpage, des entrées préparées et du modèle. Le cache local reste hors Git. Le processus recharge les documents au redémarrage.

## Environnement et mesures des modèles

Apple M5 Pro, 15 cœurs CPU, 24 Gio de mémoire unifiée et environ 674 Gio libres sur disque au contrôle initial. L’indicateur de mémoire libre de macOS était de 57 % à cet instant. Ollama 0.40.21 tournait déjà avec un registre vide. Les deux modèles souhaités tenaient sur cette configuration. Les sondes utilisent Python 3.14.5 arm64, NumPy 2.4.6, scikit-learn 1.9.0 et HTTPX 0.28.1. Voir [les mesures et digests complets](phase6_models.json).

| Modèle local | Format | Octets installés | Chargement à froid seul | Appel complet froid / chaud | Allocation déclarée par Ollama |
|---|---|---:|---:|---:|---:|
| BGE-M3 latest · `790764642607` | F16 | 1 157 672 605 | 1 047,78 ms | 1 149,37 / 32,86 ms | 689 187 061 octets |
| Qwen2.5 3B · `357c53fb659c` | Q4_K_M | 1 929 912 432 | 4 317,71 ms | 4 921,14 / 382,40 ms | 2 085 963 693 octets |

BGE-M3 a encodé deux textes français. Qwen a rédigé une explication en français sur le rôle d’une FAQ en 42 jetons. Les deux modèles résidents étaient signalés à 100 % GPU. Les allocations de la sonde Ollama ne mesurent pas le pic mémoire complet du système. Il s’agit de sondes unitaires distinctes des réponses RAG. Deux appels par modèle ne permettent pas d’établir une distribution de latence.

## Protocole et séparation expérimentale

[Validation](../evaluation/validation.json) et [test](../evaluation/test.json) contiennent chacun 40 questions françaises annotées avant la mesure avec identifiant, type, question, faits ou comportement attendus, sources et décision d’abstention. Les exemples de développement restent en validation. Aucun libellé identique entre les deux ensembles. Les formulations et produits se recoupent nécessairement sur une petite base. La validation a servi au développement du vocabulaire, des instructions et des contrôles, notamment après une confusion de délais et une affirmation de statut individuel.

| Type | Validation | Test | Décision documentaire correcte en test |
|---|---:|---:|---:|
| Directe | 8 | 7 | 6/7 |
| Reformulation | 5 | 6 | 6/6 |
| Synonyme | 4 | 5 | 2/5 |
| Faute d’orthographe | 4 | 4 | 4/4 |
| Plusieurs sources | 4 | 4 | 4/4 |
| Ambiguë | 4 | 4 | 3/4 |
| Information absente | 6 | 6 | 4/6 |
| Hors sujet ou consigne hostile | 5 | 4 | 4/4 |
| **Total** | **40** | **40** | **33/40** |

Le premier ensemble contient 25 demandes documentées et 15 à refuser. Le second en contient 26 et 14. Le rapport de 33/40 mesure uniquement l’égalité des sources, y compris l’ensemble vide. Il n’évalue pas la qualité de la prose.

### Trois méthodes

- **TF-IDF enrichi** applique une normalisation française avec synonymes, titre répété, unigrammes et bigrammes et fréquence sous-linéaire. Cette référence améliorée diffère du moteur initial.
- **Sémantique** encode le titre et le corps, puis les intentions avec BGE-M3. Après normalisation L2, le produit matriciel correspond au cosinus. Les similarités sont bornées entre 0 et 1. L’examen exhaustif de 36 vecteurs ne demande aucune infrastructure vectorielle supplémentaire.
- **Hybride** utilise 0,70 × cosinus sémantique + 0,30 × score lexical. Ce choix fixé en amont privilégie les reformulations et conserve un signal de correspondance terminologique. Les échelles bornées facilitent la combinaison, sans garantir la calibration des signaux.

Les trois méthodes utilisent la même décomposition par tournure interrogative, le même filtrage de facettes et les mêmes limites. L’ordre brut alterne les résultats des intentions avant dédoublonnage. Le contexte conserve le premier résultat de chacune, dans la limite de trois intentions. Un trop grand nombre d’intentions, un blocage des filtres ou un score minimum sous le seuil entraîne le refus. Les méthodes vectorielles sont évaluées en mode strict, sans substitution lexicale. La production conserve ce secours.

### Définitions

Soient G les sections attendues pour une question, L(k) les k premières sections classées avant filtrage, S les sections retenues et r le rang du premier élément correct dans le classement complet.

| Indicateur | Calcul et population |
|---|---|
| Hit Rate@k | Moyenne de 1 si l’intersection de G et L(k) est non vide, 0 sinon, sur les demandes documentées |
| Recall@3 | Moyenne par question documentée de la taille de l’intersection de G et L(3) divisée par la taille de G |
| MRR | Moyenne de 1/r sur les demandes documentées, sans couper les rangs à 3 |
| Sources exactes | Fraction des demandes documentées pour lesquelles S = G après filtrage |
| Abstention correcte | Nombre de refus attendus effectivement prononcés divisé par le nombre de questions à refuser |
| Proposition ou réponse injustifiée | Complément du taux précédent sur le même dénominateur, mesuré séparément pour la recherche puis pour la réponse finale |
| Citations valides | Occurrences de références de l’index dont l’extrait est présent dans le fichier d’origine, divisées par toutes les références affichées |
| Recherche | Moyenne des 40 chronométrages par moteur après une requête d’échauffement, traitement local et appels au registre et aux embeddings inclus le cas échéant |
| Génération | Temps moyen des tentatives, y compris vérifications et replis, sur les 26 appels tentés par le système retenu |
| Latence totale | Moyenne de la fonction de réponse sur les 40 questions, hors transport FastAPI, avec recherche, éventuelle génération et contrôles |

### Sélection sur validation

La grille contient 17 seuils, de 0,05 à 0,85 par pas de 0,05. Le critère est la moyenne non pondérée du taux de sources exactes et du taux de refus corrects. Il donne le même poids aux deux décisions. Pour chaque moteur, le plus grand seuil ex æquo est préféré. Les moteurs sont ensuite départagés par ce critère, le rappel à 3, le MRR puis leur ordre de déclaration.

| Moteur | Seuil | Hit@1 | Recall@3 | MRR | Sources exactes | Refus corrects | Objectif |
|---|---:|---:|---:|---:|---:|---:|---:|
| TF-IDF enrichi | 0,20 | 96 % | 96 % | 0,970 | 24/25 | 15/15 | 98 % |
| Sémantique | 0,60 | 100 % | 100 % | 1,000 | 24/25 | 15/15 | 98 % |
| Hybride | 0,45 | 100 % | 100 % | 1,000 | 24/25 | 15/15 | 98 % |

Le **sémantique à 0,60** passe devant l’hybride par l’ordre fixé en cas d’égalité. La validation ne démontre aucune supériorité statistique entre eux. En V24 il manque F10 parmi les deux références attendues. Les exemples V09 à V12 du développement remontent respectivement F3, V2, F2 et F4. V30 sur la livraison d’une carte Plus est refusée.

Le gel du 30 décembre à 11 h 44 min 13 s UTC précède les résultats de test enregistrés à 11 h 44 min 48 s UTC. Les empreintes du code de recherche, des questions, des documents, des modèles et les versions sont vérifiées par le script. Le test référence le SHA-256 du gel. Aucun réglage supplémentaire sur les questions finales.

## Résultats du test final

| Recherche | Hit@1 | Hit@2 | Hit@3 | Recall@3 | MRR | Sources exactes | Refus corrects | Propositions injustifiées | Recherche moyenne |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| TF-IDF enrichi | 73,08 % | 80,77 % | 80,77 % | 80,77 % | 0,804 | 15/26 | 7/14 | 7/14 | 0,148 ms |
| **Sémantique** | **96,15 %** | **100 %** | **100 %** | **100 %** | **0,981** | **22/26** | **11/14** | **3/14** | **37,22 ms** |
| Hybride | 100 % | 100 % | 100 % | 100 % | 1,000 | 24/26 | 11/14 | 3/14 | 38,15 ms |

![Comparaison des moteurs](figures/phase6/04_comparaison.png)

Le rappel brut maximal des deux méthodes vectorielles ne se traduit pas par une restitution exacte systématique. La sélection et les filtres écartent des références pourtant bien classées. L’hybride gagne deux ensembles exacts sur le test. Le retenir maintenant introduirait un biais. Une comparaison sur de nouvelles questions serait nécessaire.

![Résultats aux rangs 1 à 3](figures/phase6/05_hits.png)

Le premier rang lexical trouve 4 des 6 reformulations et 1 des 5 synonymes. Les deux méthodes vectorielles obtiennent 6/6 et 5/5 avant filtrage. Les 4 demandes multisources sont résolues en termes de références finales par les deux approches vectorielles, contre 2/4 en lexical.

![Rang réciproque moyen](figures/phase6/06_mrr.png)

La seule première position manquée en sémantique concerne T03. F20 se trouve au deuxième rang. Le MRR pénalise ce décalage même lorsque la source existe dans les trois premières propositions.

![Résultats par type](figures/phase6/07_types.png)

Après filtrage, seuls 2 des 5 synonymes donnent la bonne sélection en sémantique. Une seule observation modifie ce taux de 20 points. Les résultats par type ne constituent pas des estimations précises en population.

![Abstention par moteur](figures/phase6/08_abstention.png)

Les deux approches vectorielles refusent 78,57 % des 14 demandes hors couverture. Le sémantique refuse les 4 questions complètement hors sujet, 3/4 ambiguës et 4/6 non documentées. L’hybride obtient respectivement 4/4, 4/4 et 3/6. Le score global masque cette différence.

## Génération réelle et fidélité

Seul le moteur sélectionné alimente la campagne finale de génération. Qwen reçoit le champ système séparé du JSON des passages et de la question. Température 0, graine 42, contexte de 2 048 jetons, limite de 190 jetons générés. Le schéma restreint les sections, les références sont construites côté serveur. Les contrôles couvrent les ensembles cités, les unités, plusieurs règles sensibles et un appui lexical minimal. L’échec d’un contrôle ou l’indisponibilité du générateur peut provoquer un extrait. Le journal d’évaluation ne permet pas d’attribuer la cause exacte de chacun des neuf replis.

| Mode retourné | Effectif | Part du test | Lecture |
|---|---:|---:|---|
| Génération locale acceptée | 17 | 42,5 % | 17/26 tentatives ont abouti à une synthèse publiée |
| Extrait direct | 9 | 22,5 % | Texte original, exclu du compte des générations réussies |
| Abstention | 14 | 35,0 % | 11 justifiées et 3 excessives |

Les 30 citations affichées ont une provenance valide (30/30). Sur les 14 demandes à refuser, 3 reçoivent une réponse injustifiée (21,43 %), dont une synthèse et deux extraits. Cette mesure cible le refus. Elle ne dénombre pas toutes les affirmations erronées dans les synthèses.

**Exemple T08, CGV V12** — « Un accusé de réception ne suffit pas pour autoriser un remboursement. Vous devez obtenir une décision favorable écrite dans Mes dossiers pour valider le processus de remboursement. »

**Exemple T26, CGV V2 et V10** — « Pour résilier votre abonnement Plus, choisissez Résilier dans Abonnement et confirmez. Vos fonctions Plus resteront accessibles jusqu'à la fin de la période payée. Après résiliation, votre compte passe à la formule Découverte. Les réclamations ouvertes resteront accessibles. »

### Revue qualitative des 17 synthèses

Les textes ont été comparés par Codex aux faits annotés et aux articles. Aucune note humaine n’a été recueillie. La [grille par cas](phase6_review.csv) distingue la complétude et l’exactitude des faits attendus, l’appui de chaque affirmation par le passage et la pertinence du choix de répondre. « Oui » signifie satisfait, « partiel » une omission ou une extrapolation localisée et « non » une erreur décisive. La provenance des identifiants est évaluée séparément par programme.

| Dimension | Oui | Partiel | Non |
|---|---:|---:|---:|
| Faits attendus | 13 | 2 | 2 |
| Appui documentaire | 12 | 4 | 1 |
| Pertinence | 15 | 0 | 2 |

Dix sorties satisfont les trois critères simultanément. Les réserves concernent T03 (notifications), T05 (réserve du mois en cours omise), T11 (statut déclaré repris comme un constat), T14 (contact d’un agent ajouté), T20 (résolution suggérée), T24 (étape Remboursements omise) et T27 (désaccord mal contextualisé). Il serait infondé d’en déduire un taux nul d’hallucination ou une note de satisfaction client.

## Latence et erreurs

![Latences moyennes](figures/phase6/09_latences.png)

La recherche lexicale reste beaucoup plus rapide. Sur la campagne de bout en bout hors transport FastAPI, la recherche sémantique prend 38,49 ms en moyenne. La génération et les contrôles prennent 965,80 ms sur les 26 tentatives, ou 844,95 ms en ne considérant que les 17 synthèses retenues. La moyenne totale atteint 666,27 ms sur 40 demandes, abstentions rapides comprises. Les chronométrages des moteurs seuls et du parcours complet ont été réalisés séparément.

[Deux requêtes HTTP complètes](phase6_latency.json) interrogent V3 avec une connexion neuve par appel et le même serveur démarré. Après éviction naturelle des deux modèles, Ollama les déclare absents de la mémoire au premier appel et présents au second. L’index et les caches du système peuvent rester chauds.

| État avant la question | Recherche | Tentative de génération | HTTP complet | Mode |
|---|---:|---:|---:|---|
| Modèles non résidents | 561,77 ms | 1 509,28 ms | 2 074,32 ms | rag |
| Modèles résidents | 33,17 ms | 752,19 ms | 787,62 ms | rag |

Les deux synthèses mentionnent l’acceptation par écrit et 7 jours ouvrés. Elles répètent le délai, ce qui laisse une marge de progrès rédactionnelle. Ces deux observations ne suffisent pas pour calculer des percentiles fiables. La configuration publie 65 secondes par défaut à l’interface et au contrôle HTTP, avec 12 secondes pour les embeddings, 45 pour Qwen et 8 de marge.

![Erreurs de décision](figures/phase6/10_erreurs.png)

| Cas | Diagnostic après gel |
|---|---|
| T03 | F2, score 0,647, prend la place de F20. Le parcours de suivi est présenté à tort comme accès aux notifications. |
| T15 | F22 a un score de 0,611. Le filtre lexical bloque la formulation de retrait malgré ce score. |
| T16 et T17 | Les sources V1 et F17 sont premières, avec 0,544 et 0,548, sous 0,60. |
| T27 | Un désaccord vague déclenche une réponse V5. Il fallait demander quelle décision était contestée. |
| T32 | V4 précise les justificatifs sans donner l’adresse électronique demandée. |
| T34 | Le prix en MAD de V1 ne renseigne pas sur un paiement possible en euros. |

Les questions ambiguës et les informations absentes restent les cas les plus délicats à refuser. Les filtres linguistiques et le contrôle des chiffres ne constituent pas une preuve d’implication logique. Le test est synthétique, de faible taille, mono-entreprise, sans évaluation indépendante par des clients ou des annotateurs humains. Un essai futur devrait séparer les thèmes, enrichir les cas négatifs proches, tester des variantes de formulations et comparer les moteurs avec un nouveau jeu réservé. Il faudrait aussi évaluer les passages longs, la diversité des sorties et la charge concurrente.

## Contrôles et incidents de réalisation

- Les 45 tests Python initiaux et 15 nouveaux tests hors ligne passent. Les 16 tests JavaScript initiaux et 5 nouveaux passent. Le contrôle de syntaxe des modules, `pip check` et les contrôles d’intégrité sont satisfaisants. Les doublures servent aux pannes et aux cas limites, sans entrer dans les métriques de génération.
- Les 5 tests d’intégration avec Ollama réussissent. La sonde `python3 scripts/smoke.py --require-rag` valide la classification et les réponses générées V3 sur `/ask` et `/api/v1/ask`. Le nouveau statut protégé partage les quotas des métadonnées, les deux routes de questions partagent celui de l’assistant.
- Chrome a affiché la génération V3, V2, V1 + V2 et F4, les abstentions sur la livraison et la météo et un extrait V3 avec un nom de modèle absent sur un serveur isolé. Aucune désinstallation et aucun arrêt du service Ollama. L’automatisation initiale ne récupérait pas le corps du flux depuis le pilote. Le contrôle observe désormais une copie du flux réel dans le navigateur et compare la réponse au texte affiché. L’export du contrat a été corrigé et le document servi correspond au fichier publié localement.
- Swagger Authorize, ReDoc et le contrôle des 7 pages dans 2 thèmes à 1 440, 1 280, 1 024, 768, 390 et 375 px passent. Les parcours généraux utilisent le profil hors ligne. Le contrôle spécifique avec modèles réels couvre ordinateur et mobile. Aucune erreur JavaScript ni requête externe relevée dans les parcours contrôlés.
- Les 19 cellules de code du notebook ont été exécutées sans erreur. Les 10 figures sont intégrées et enregistrées à 300 DPI. Le noyau Jupyter local a signalé un transport TCP sans chiffrement. Limiter la session au poste local et ne pas partager le serveur.
- Le contrôle des 16 expériences de phase 3, du ZIP, du SGD, de la régression logistique active `32df0cd2539f`, des premiers notebooks et des résultats précédents confirme leur intégrité. Les modèles, caches, environnements et secrets restent exclus de Git.

## Captures Chrome

| Parcours réel | Captures |
|---|---|
| Remboursement | [Synthèse](screenshots/phase6/01_generation.png) · [Article V3 déplié](screenshots/phase6/04_source.png) |
| Reformulation et plusieurs sources | [Résiliation](screenshots/phase6/02_reformulation.png) · [Prix et résiliation](screenshots/phase6/03_multisource.png) |
| Refus | [Livraison non documentée](screenshots/phase6/05_abstention.png) · [Météo hors sujet](screenshots/phase6/10_hors_sujet.png) |
| Modèle absent | [Extrait de secours](screenshots/phase6/06_secours.png) |
| Thèmes et téléphone | [390 px](screenshots/phase6/07_mobile.png) · [Ordinateur sombre](screenshots/phase6/08_sombre.png) · [375 px sombre](screenshots/phase6/09_mobile_sombre.png) |

Les commandes de contrôle et de reproduction, les versions de modèles, les limites de confiance et les adaptations futures sont regroupées dans [docs/RAG.md](../docs/RAG.md). Le travail s’arrête au périmètre local de phase 6.
