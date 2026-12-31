# ReclaML — Conception de l’interface et intégration REST v1

**EMSI Casablanca · 5ème année ingénieur Intelligence Artificielle et Data**
Développement et déploiement d’applications intelligentes · Sujet 5
Walid Faddol · 30 décembre 2026

## 1. Objectif et état initial

L’objectif est d’aider un opérateur à orienter une réclamation anglaise, à comprendre les alternatives proposées et à décider quand relire le récit. Un parcours distinct permet d’interroger en français une FAQ et des conditions fictives. Les performances scientifiques doivent rester clairement séparées de l’activité de démonstration.

Au commit `58df21e`, les 45 tests Python, le test HTTP, les vérifications de phase 3 et le parcours Chrome historique réussissaient. L’ancienne interface combinait un champ de clé permanent avec deux onglets, utilisait les alias historiques et plafonnait la saisie à 6 000 caractères. L’API v1 proposait déjà les lots, les métadonnées et les descriptions des classes. La refonte réutilise ces services. Les routes, la politique CSP, l’authentification et les quotas côté serveur restent inchangés.

## 2. Architecture et décisions graphiques

L’application est servie sur une seule origine par FastAPI. Les liens de navigation emploient des fragments, ce qui conserve la session lors des changements de vue et permet les commandes précédent et suivant. Aucun service tiers n’est requis pour la démonstration.

| Ressource locale | Responsabilité |
|---|---|
| `web/index.html` et `web/app.js` | Structure HTML5, navigation, cycle de session, événements et dialogues |
| `web/api.js` | Routes autorisées, authentification, annulation, délai de 20 secondes, gestion des erreurs et de Retry-After |
| `web/session.js` | Données temporaires, calculs, validation et exemples fictifs |
| `web/ui.js` et `web/views.js` | Composants communs, formulaires, tableaux, analyses de session et assistant |
| `web/science.js` et `web/science.json` | Graphiques et tableaux des expériences gelées |
| `web/csv.js` et `web/exemple.csv` | Lecture locale bornée, export et huit exemples de soutenance |
| `web/style.css` | Variables de thème, grilles, focus, états et adaptation aux écrans |
| `web/logo.svg` et `web/routing.svg` | Logo original, favicon partagé et illustration du routage |
| `web/icons.svg` et `web/dm-sans.woff2` | Sélection locale de Lucide Static 0.468.0 et DM Sans variable via Fontsource 5.2.8 |

Le motif de deux bulles superposées relie le classement à la recherche documentaire. L’indigo signale les actions principales et la navigation active. Le turquoise identifie les états disponibles, l’ambre les recommandations de relecture. Les libellés explicitent le sens des couleurs. La barre latérale est rétractable puis devient un menu sous 881 px. Les lignes des tableaux d’activité deviennent des fiches sur les petits écrans. Les graphiques utilisent CSS et HTML avec des nombres lisibles. Les licences sont conservées dans [LICENSE-font.txt](../web/LICENSE-font.txt) et [LICENSE-icons.txt](../web/LICENSE-icons.txt).

## 3. Provenance et interprétation des données

| Vue | Source | Signification |
|---|---|---|
| Connexion et paramètres | `/health`, `/ready`, `/api/v1/model/info`, `/api/v1/categories`, `/openapi.json` | Derniers états vérifiés, configuration et quotas |
| Classification | `POST /api/v1/predict` | Top 3 en ordre décroissant sans renormalisation |
| Lot | `POST /api/v1/predict/batch` | Une requête atomique, ordre du fichier conservé |
| Assistant | `POST /api/v1/ask` | Mode effectif, réponse et sources renvoyées |
| Historique et tableau de bord | Objets en mémoire dans l’onglet | Indicateurs des classifications conservées uniquement |
| Performances | Informations du modèle actif et agrégats historiques | Validation, test historique et étude de relecture séparés |

Pour chaque récit, la session retient le meilleur score, les alternatives, le drapeau de relecture et les métadonnées utiles. La clé d’une ligne combine l’identifiant de requête et sa position. Les changements de page n’ajoutent aucune ligne. La moyenne des temps regroupe les observations par requête. La moyenne des scores porte sur les récits. Les vues utilisent les résultats encore présents après suppression. La distribution des scores s’affiche à partir de cinq observations. Ce seuil de présentation évite un graphique presque vide et ne constitue aucun critère statistique.

Le parcours illustré a produit dix classifications réelles de récits synthétiques en trois requêtes. Le tableau de bord indique huit familles, une recommandation de relecture et un score moyen de 91,3 %. Ces valeurs décrivent uniquement ce parcours. Le récit ambigu a reçu un score principal de 20,19 % et les alternatives ont obtenu 15,40 % et 14,76 %. Les autres familles conservent le reste de la masse. Aucune exactitude de session ne peut être calculée en l’absence de vérité terrain indépendante.

### Données scientifiques

Le script [export_ui.py](../scripts/export_ui.py) relit [les expériences](phase3_results.json), [le comparatif CSV](model_comparison.csv) et [l’étude des seuils](phase4_study.json). Il vérifie la concordance des métriques de validation, de l’empreinte de la validation et de celle du candidat. Seuls les agrégats autorisés sont projetés dans [science.json](../web/science.json). Ce fichier statique est public sur l’origine locale. Aucun rapport complet, chemin d’artefact, modèle ni texte du corpus n’y figure.

- La comparaison initiale concerne six algorithmes à représentation commune. Le F1 macro de validation de la logistique passe de 81,68 % à 82,11 % après optimisation.
- Sur les 18 000 observations de test historique, la logistique obtient 84,47 % d’accuracy et 82,05 % de F1 macro. Le SGD historique obtient respectivement 84,03 % et 81,68 %. Le test avait déjà été consulté. Les écarts ne prouvent pas une supériorité sur une nouvelle population.
- La matrice utilise les effectifs bruts et une intensité rapportée au total de chaque ligne réelle. Les petits effectifs minoritaires doivent être considérés lors de la lecture.
- Au seuil étudié de 60 %, 81,48 % des observations de validation sont acceptées, avec 91,12 % d’exactitude conditionnelle. La capacité de 20 % de relecture est une hypothèse de phase 4. Le statut visuel ne crée pas de tâche pour un agent.

## 4. Sécurité et confidentialité

La clé existe temporairement dans le champ de connexion puis dans la fermeture JavaScript du client HTTP. Les redirections sont refusées pour les appels applicatifs et seules les routes métier de la liste autorisée reçoivent l’en-tête. La déconnexion annule les demandes en cours et remplace l’état en mémoire. Les textes de formulaires, du CSV et de l’assistant sont échappés avant insertion. Les journaux serveur et le contrat de sécurité restent ceux de la phase 4.

Le navigateur vérifie le poids du fichier avant lecture puis le poids du JSON encodé. Le service reste responsable des vérifications finales, notamment celles qui nécessitent le vocabulaire TF-IDF. Les exports protègent contre les préfixes de formule et contiennent le texte complet. Ils doivent être traités comme des fichiers sensibles. La fermeture d’une session ne peut pas effacer les téléchargements, le presse-papiers ou une clé enregistrée volontairement dans un gestionnaire du navigateur.

## 5. Protocole de vérification

Les parcours reproductibles utilisent Chrome 149.0.7827.103, Playwright et un serveur Uvicorn local éphémère créé depuis l’application réelle. Une clé aléatoire temporaire est utilisée en mémoire. Les appels distants sont bloqués et comptabilisés. Un contrôle distinct a aussi été réalisé sur le serveur principal au port 8000. La base de test est Python 3.14.5, scikit-learn 1.9.0 et Node 22.24.0.

| Contrôle | Observation |
|---|---|
| Régression Python | 45 tests réussis avant et après refonte |
| JavaScript | 16 tests réussis avec le lanceur natif Node |
| Authentification | Mauvaise clé refusée par HTTP 401 puis authentification valide, champ masqué et affichage contrôlé |
| Classement | Affichage comparé aux trois scores HTTP, seuil et relecture vérifiés, 10 000 caractères acceptés, 10 001 conservés et refusés côté client |
| Lot | Modèle téléchargé, fichier vide refusé, ajout et suppression, glisser-déposer, huit familles observées et ordre des résultats exportés vérifié |
| Historique | Recherche, filtres, tri, détails, pagination, suppressions et export |
| Documentation | Authorize Swagger, requête protégée 200 et ReDoc |
| Assistant | Extrait V3 et délai de sept jours ouvrés vérifiés, abstention hors sujet, changement et effacement de conversation |
| Session | Déconnexion, retour navigateur, nouvelle connexion vide et absence de stockage des textes dans les mécanismes de stockage de l’application |
| Console et réseau | Zéro erreur JavaScript inattendue et zéro appel externe du parcours. Le 401 intentionnel est isolé |
| Confidentialité HTTP | Accès direct à six chemins privés refusé par 404. Contrôle de la CSP et des fichiers réellement servis |
| Contrôles ML | Empreintes du ZIP, des deux modèles, des notebooks et des résultats précédents inchangées |

Les tests unitaires du client HTTP utilisent des réponses simulées pour reproduire les erreurs, le délai dépassé et la limitation 429. Une interception Playwright retarde volontairement une demande de classement pour vérifier le double envoi et la fermeture de session. Les résultats de classement affichés, les réponses documentaires et les graphiques des captures utilisent les services réels et les agrégats enregistrés. Aucun modèle de classification n’a été réentraîné.

### Adaptation des écrans

| Largeur CSS | Navigation testée | Pages métier en clair et sombre | Débordement horizontal de page |
|---:|---|---:|---|
| 1 440 | Latérale | 7 sur 7 | Aucun |
| 1 280 | Latérale | 7 sur 7 | Aucun |
| 1 024 | Latérale rétractable | 7 sur 7 | Aucun |
| 768 | Menu mobile | 7 sur 7 | Aucun |
| 390 | Menu mobile | 7 sur 7 | Aucun |
| 375 | Menu mobile | 7 sur 7 | Aucun |

La connexion a également été contrôlée pour chaque taille dans les deux thèmes. Le contrôle dimensionnel couvre donc 96 combinaisons de vue, largeur et thème. Les captures retenues représentent une sélection de ces états. Les parcours au clavier couvrent notamment Tab, Entrée, Échap et le focus visible. Les tests avec réduction des animations sont passés. Le contrôle facultatif axe-core 4.10.3 sur les 19 états capturés n’a signalé aucune violation avec les filtres wcag2a, wcag2aa et wcag21aa après correction. Le contrôle automatique ne remplace pas une validation complète avec lecteur d’écran.

### Défauts repérés pendant la validation

Le premier rendu masquait le texte de bienvenue sur fond clair en raison de la priorité d’une règle CSS. La couleur du bloc a été rétablie. Deux cellules de la matrice avaient un contraste insuffisant. Le choix du texte clair ou foncé a été revu. Les tableaux de session imposaient un balayage horizontal sur téléphone. Leur disposition compacte en fiches conserve les principales données et les actions. Un redimensionnement pouvait aussi refermer les sources dépliées. Le changement de point de rupture ajuste désormais la navigation sans reconstruire le contenu.

Les validations ont porté sur Chrome sur Mac avec différentes dimensions CSS. Aucun téléphone physique, ordinateur Windows ou navigateur Safari n’a été certifié. La génération par LLM reste hors périmètre. Les quotas en mémoire restent partagés par processus. Les durées de traitement dans les captures peuvent varier.

## 6. Reproduction

Depuis la racine, avec les artefacts locaux, Chrome et l’environnement de contrôle du [guide API](../docs/API.md), exécuter les commandes suivantes. Le contrôle navigateur peut régénérer les captures en ajoutant `--capture`. Les horaires et temps de traitement changent alors.

```bash
source .venv-api/bin/activate
python3 scripts/export_ui.py
python3 -m pip check
python3 -m unittest discover -v
node --check web/app.js
node --test tests/ui.test.mjs
python3 scripts/run_phase3.py verify
python3 scripts/import_data.py
python3 scripts/check_api_browser.py
python3 scripts/check_ui.py
```

Pour reproduire le contrôle d’accessibilité, fournir à `--axe` le chemin d’une copie locale de confiance de `axe.min.js` version 4.10.3. Cet outil de contrôle ne fait pas partie du site. Le test HTTP `python3 scripts/smoke.py` requiert également le serveur principal démarré.

### Préparation de la phase 8

Le Dockerfile existant prévoit `COPY web/ web/`. Tous les actifs de l’interface sont directement sous `web/` et correspondent à la règle actuelle `!web/*`. Vérifier ultérieurement leur présence et les types MIME des modules, de la police et du SVG dans l’image. Les agrégats et le CSV de démonstration devront être disponibles dès la construction. Aucun compilateur frontend ni serveur Node ne sera requis à l’exécution.

La configuration actuelle de l’image prévoit le SGD historique. Pour le profil logistique, prévoir en phase 8 l’inclusion sélective ou le montage en lecture seule du candidat validé, une sonde de disponibilité, l’injection sécurisée de la clé et la vérification de l’hôte autorisé. Maintenir l’exclusion des autres expériences, du ZIP et des secrets. Aucun fichier de déploiement n’a été modifié et aucune image n’a été construite pendant cette phase.

## 7. Captures réelles

Toutes les saisies illustrées sont fictives. Les captures sont réalisées hors saisie de la clé, sans affichage des en-têtes. Les vues longues utilisent la capture de page entière.

| Vue | Ordinateur | Téléphone simulé |
|---|---|---|
| Connexion | [Accès local](screenshots/phase5/01_connexion.png) | [375 px](screenshots/phase5/14_mobile_connexion.png) |
| Tableau de bord | [Vide](screenshots/phase5/02_session_vide.png) · [Après analyse](screenshots/phase5/07_tableau.png) | [390 px](screenshots/phase5/13_mobile_tableau.png) |
| Classification | [Saisie](screenshots/phase5/03_classification.png) · [Résultat](screenshots/phase5/04_resultat.png) · [Relecture](screenshots/phase5/05_relecture.png) | [390 px](screenshots/phase5/13_mobile_classification.png) |
| Lot | [Prévisualisation et résultats](screenshots/phase5/06_lot.png) | [390 px](screenshots/phase5/13_mobile_lot.png) |
| Assistant | [Source V3 ouverte](screenshots/phase5/08_assistant.png) | [390 px](screenshots/phase5/13_mobile_assistant.png) |
| Historique | [Dix résultats](screenshots/phase5/09_historique.png) | [390 px](screenshots/phase5/13_mobile_historique.png) |
| Performances | [Études et matrice](screenshots/phase5/10_performances.png) | [390 px](screenshots/phase5/13_mobile_performances.png) |
| Paramètres et thèmes | [Paramètres](screenshots/phase5/11_parametres.png) · [Mode sombre](screenshots/phase5/12_sombre.png) | Contrôle automatisé |

[Guide de l’interface et scénario de soutenance](../docs/INTERFACE.md)
