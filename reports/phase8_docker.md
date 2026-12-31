# ReclaML • Phase 8 — Déploiement Docker et validation de bout en bout

> Ce bilan décrit l’ancienne campagne Docker du 30 décembre. Pour installer la version distribuée, suivre le [guide actuel](../DEMARRAGE_RAPIDE.md). Les commandes et scripts de mesure de cette campagne ne sont pas requis.

**EMSI Casablanca · Walid Faddol · 5ème année ingénieur IA et Data · Sujet 5**

[Procédure illustrée](../docs/DEPLOIEMENT.md) · [Exploitation](../docs/DOCKER.md) · [Reprises](../docs/TROUBLESHOOTING.md) · [Mesures et échantillons](phase8_benchmark.json) · [Contrôles et réponses réelles](phase8_verification.json)

## 1. Décision technique

Pour le jury, retenir le mode autonome avec le profil rag, préparé à l’avance. La version active reste **32df0cd2539f**, régression logistique avec 90 000 variables TF-IDF. Le seuil de relecture est de 60 %. L’API a conservé son registre local. L’ancien SGD est embarqué pour le retour arrière. Aucune modification de src, du frontend, des quatre notebooks ou des références scientifiques. Aucune campagne d’apprentissage ou de génération scientifique relancée.

![Architecture des services](figures/phase8/01_architecture.png)

Le navigateur utilise une seule origine. Le classifieur est chargé depuis l’image. Les questions arrivent au moteur documentaire uniquement à la demande de l’utilisateur. L’arrêt du suivi ou du générateur n’interrompt pas la classification.

## 2. Environnement et contexte de construction

Point de départ Git `c6b3acd`. Mac Apple M5 Pro arm64, macOS 27.3, 15 processeurs logiques et 24 Gio de RAM. Lors de l’audit, environ 5,9 Gio disponibles et 668 Gio libres sur disque. Moteur Linux arm64, 15 CPU, 8 318 771 200 octets de RAM. Docker Desktop 4.103.0, client et moteur 29.10.2, Compose 5.8.1. À l’arrivée, six images, quatre conteneurs arrêtés et trois volumes préexistants. Aucune maintenance globale du moteur.

| Image locale | Origine | Taille inspectée en octets |
|---|---|---:|
| reclaml-api:8.0 · 78c871d0543e | Construite sur ce Mac, Python 3.14.5 slim trixie | 759 978 574 |
| ollama/ollama:0.40.21 | Image officielle, digest fixé | 6 256 892 796 |
| ghcr.io/mlflow/mlflow:v3.19.0 | Image officielle, profil ops | 1 386 308 362 |

Tailles Docker inspectées, distinctes de l’espace incrémental disque et des octets téléchargés. L’image applicative sert aussi au relais et à l’initialisation. FastAPI 0.137.2, Uvicorn 0.49.0, NumPy 2.4.6, SciPy 1.18.0 et scikit-learn 1.9.0 sous Linux arm64. Installation binaire avec 24 versions contraintes, pip check réussi. Aucun paquet DVC ou MLflow dans l’interpréteur d’inférence.

![Cycle de construction](figures/phase8/03_cycle.png)

Deux premiers essais ont révélé des droits insuffisants sur les répertoires parents des poids pour le compte applicatif. Le contexte initial transférait 54,14 Mo. Une liste positive limite les fichiers, les répertoires des modèles sont traversables en 0555 et les poids lisibles en 0444. Les deux modèles sont chargés en fin de build sous UID 10001. La construction de référence de la version corrigée a pris **39,848 s**, avec base déjà disponible et cache pip dédié. La suivante a pris **0,327 s**. Le temps de première installation sur une autre machine dépendra du réseau.

Un export BuildKit de type scratch a livré **39 fichiers, 8 210 888 octets** de contenu utile. Chaque SHA-256 correspond à son fichier sous /app dans une instance sans réseau ni secret. La liste exacte figure dans le JSON de contrôle. Les métadonnées de build ne sont pas comprises. Ni ZIP, ni historique Git, ni données de suivi, ni notebooks, ni clé Docker. Le test d’export privé de la paire de modèles a créé deux fichiers.

## 3. Services, sécurité et tolérance aux pannes

![Réseaux et communication](figures/phase8/02_reseau.png)

La publication directe du service sur le seul réseau interne était inaccessible dans cet environnement. Le relais TCP ingress dessert exclusivement app sur 8000. Il publie 127.0.0.1:8080. L’identifiant d’une requête envoyée sur ce port a été retrouvé dans les journaux du conteneur app. Les serveurs natifs 8000, 11434 et 5001 ont été conservés.

- Mode A testé avec le relais local restreint et l’Ollama du Mac. Réponse générée V3 confirmée.
- Mode B testé avec réseau private interne, boucle locale partagée par app et Ollama, aucun port Ollama publié. Le cache en mémoire temporaire est accessible en écriture. Les contrôles de phase 6 et la validation des URL restent intacts.
- Les quatre services persistants ont renvoyé healthy. Le processus ponctuel storage, sans réseau, s’est terminé en 0. La racine des services persistants est en lecture seule, les capabilities sont retirées et l’élévation de privilèges interdite. Les clés native et Docker sont séparées. Les restrictions d’hôte, CORS, quotas et validations restent celles de la phase 4.
- Instance isolée sans modèle actif, health à 200, ready et predict à 503, puis état unhealthy. Instance SGD isolée, classement Prêt immobilier avec la version c59f63846f98, puis 429 et Retry-After sous quota réduit. Un binaire volontairement invalide dans un dossier temporaire a été rejeté. Le service principal reste en logistique.
- MLflow Docker sur 5002 dispose de son propre stockage. Deuxième passage de l’import, **53 copies contrôlées et zéro création**. Sur le serveur natif, six expériences, 53 runs et versions 1 baseline et 2 champion vérifiées. Les artefacts et le registre PyFunc sont réservés à la pile native.
- Les deux volumes ont conservé leurs dates de création après stop, start, restart, down puis recréation. Environ 2,9 Gio dans reclaml8_weights et 1,9 Mio dans reclaml8_tracking au contrôle. Ces volumes partagent le disque hôte.

## 4. RAG et démonstration hors ligne

Les modèles locaux ont été copiés dans le volume après contrôle, depuis une source native montée en lecture seule. Les identifiants courts Docker des enveloppes sont cd232a7a8d59 pour Qwen2.5 3B et 7d6f58682469 pour BGE-M3. Leurs révisions internes 357c53fb659c et 790764642607 sont également vérifiées. L’écart d’affichage entre les manifestes natifs et Linux est documenté dans [le vérificateur](../deploy/weights.py).

| Question de contrôle | Résultat sur 8000 et 8080 | Sources CGV |
|---|---|---|
| Remboursement accepté | Génération, 7 jours ouvrés après acceptation écrite | V3 |
| Arrêter son forfait Plus | Génération, résiliation en fin de période payée | V2 |
| Prix de Plus et résiliation | Génération, 30 MAD par mois et procédure | V1 et V2 |
| Livraison de la carte Plus | Abstention | Aucune |
| Météo de demain | Abstention | Aucune |

La recherche était sémantique. Document, titre et extrait ont été rapprochés des sections d’origine. Le JSON conserve les formulations synthétiques obtenues sur les deux plateformes. Sans Ollama, la réponse V3 en mode extrait a reproduit le passage original. Ces cinq questions contrôlent l’intégration. Elles ne constituent pas une nouvelle mesure de qualité scientifique du LLM.

Après retrait des conteneurs, la commande offline a vérifié les poids, interdit build et pull et rétabli la pile applicative en **4,889 s** sur un essai. Une classification et une génération V3 ont été vérifiées après reprise et recréation. L’absence de route par défaut dans l’espace réseau de app et Ollama a été contrôlée. Chrome a bloqué les destinations hors origine et vérifié le parcours, les documents et les résultats scientifiques. L’entrée HTTP dispose de son propre réseau, tout comme le suivi optionnel. Le Mac est resté connecté. Ce contrôle porte sur le fonctionnement local après préparation. Le téléchargement initial depuis une machine sans poids locaux et les architectures autres que Linux arm64 restent à tester.

## 5. Comparaison appariée sur localhost

Même Mac, clients HTTP persistants, alternance de l’ordre des deux plateformes à chaque itération. Huit récits fictifs du CSV. Quatre échauffements individuels et un lot avant mesure. Identité stricte de model/info et categories, du classement, de la version, du seuil et des décisions de relecture. Plus grand écart absolu de score du top 3 **4,16 × 10⁻¹⁷**, inférieur à la tolérance 10⁻¹⁰ fixée pour les arrondis numériques des bibliothèques. Aucun changement de rang.

| Opération | n par cible | Natif moyenne / médiane / P95 en ms | Docker moyenne / médiane / P95 en ms |
|---|---:|---:|---:|
| HTTP individuel | 40 | 1,232 / 0,949 / 2,503 | 1,630 / 1,594 / 2,164 |
| HTTP lot de huit | 8 | 1,157 / 1,152 / 1,329 | 1,863 / 1,889 / 2,064 |
| HTTP assistant chaud | 5 | 845,206 / 854,246 / 878,629 | 1 113,277 / 1 077,563 / 1 276,515 |
| Recherche chaude interne | 5 | 67,875 / 66,822 / 90,621 | 50,900 / 50,109 / 72,407 |
| Génération et vérifications chaudes | 5 | 774,375 / 781,828 / 787,145 | 1 058,029 / 997,177 / 1 219,211 |
| Processus Uvicorn jusqu’à ready | 5 | 1 045,867 / 962,134 / 1 291,331 | 901,652 / 854,197 / 1 053,336 |

![Latences](figures/phase8/04_latences.png)

La surcharge moyenne HTTP atteint environ 0,40 ms par requête individuelle. Le lot bénéficie de la vectorisation commune. Pour le premier appel V3 avec les deux modèles non résidents et les index documentaires présents, **2 571 ms** en natif contre **5 004 ms** en Docker. La recherche représente respectivement 839 et 849 ms et la génération avec contrôles 1 727 et 4 143 ms. Le calcul Ollama en conteneur était sur CPU. Le protocole n’isole pas la part de chaque facteur matériel. Une seule mesure froide et cinq chaudes ne permettent pas de prédire les extrêmes en production.

![Démarrage](figures/phase8/05_demarrage.png)

Chaque essai lance un processus neuf sur un port de boucle locale libre. La durée exclut le lancement de Docker Desktop, la création du conteneur et la préparation des poids. Le démarrage moyen de ce processus est plus court dans l’échantillon Linux. Les caches de fichiers et la charge du Mac limitent la généralisation.

![Mémoire](figures/phase8/06_memoire.png)

RSS observée après les requêtes, environ **58,0 Mio** sur Mac et **199,5 Mio** sous Linux. Mesure du processus FastAPI uniquement. Les règles de comptabilité des pages diffèrent entre systèmes. La VM, le générateur, le relais et le suivi ne sont pas compris.

## 6. Contrôles de non-régression

| Suite | Réussis avant | Réussis après |
|---|---:|---:|
| Python application et tests unitaires | 60 | 60 |
| JavaScript | 21 | 21 |
| Intégration réelle Ollama | 5 | 5 |
| MLOps, dont restauration isolée | 12 | 12 |
| Spécifiques Docker | — | 10 |
| **Total** | **98** | **108** |

Les vérifications suivantes sont distinctes de ce décompte.

- Syntaxe JavaScript, configuration Compose de base, profils et surcharge native. Intégrité des 150 fichiers de référence sélectionnés et des 103 entrées du manifeste. Vérification des décisions et matrices de phase 3, puis des 80 cas enregistrés de phase 6. État DVC à jour, cache et stockage mac synchronisés.
- Requêtes réelles sur health, ready, docs, redoc, openapi.json, model/info, categories, predict, predict/batch, ask et assistant/status. Contrôle des codes 401, 422, 429 et 503, des catégories, des trois modes et du refus d’accès aux fichiers privés.
- Chrome natif et Docker, sept pages sur six largeurs (1440, 1280, 1024, 768, 390, 375) et deux thèmes. Connexion, huit familles du CSV, export, relecture, historique, indicateurs, documentation, sources et déconnexion. Aucune erreur JavaScript ni requête applicative externe constatée. Swagger Authorize a permis une requête authentifiée model/info. Le test sous Chrome reste une émulation des dimensions mobiles.

## 7. Dossier de preuves

Les [captures retenues](screenshots/phase8/) comprennent [Docker Desktop](screenshots/phase8/18_docker.jpg), [l’image](screenshots/phase8/19_image.jpg), [les volumes](screenshots/phase8/20_volumes.jpg), [la sortie réelle des sondes](screenshots/phase8/21_healthchecks.png), [le classement](screenshots/phase8/04_resultat.png), [le lot](screenshots/phase8/06_lot.png), [l’assistant](screenshots/phase8/08_assistant.png), [Swagger](screenshots/phase8/15_swagger.png), [ReDoc](screenshots/phase8/16_redoc.png) et [MLflow Docker](screenshots/phase8/17_mlflow.png). Les états et durées affichés correspondent à l’instant de capture. La procédure PDF est indépendante du rapport universitaire.

## 8. Démonstration conseillée au jury

1. **0 à 30 s**. Hors projection, copier la clé avec `bash scripts/docker.sh key` et se connecter. Afficher `bash scripts/docker.sh status` et ouvrir [ready](http://127.0.0.1:8080/ready). Retrouver la version du modèle dans l’interface.
2. **30 à 75 s**. Classer un exemple de prêt immobilier. Expliquer les trois scores et le seuil. Importer `web/exemple.csv` et montrer les huit résultats et l’export CSV.
3. **75 à 135 s**. Poser la question du remboursement, ouvrir V3 et comparer la réponse au passage. Demander le prix de livraison de la carte Plus pour obtenir une abstention.
4. **135 à 165 s**. Ouvrir Swagger sans exposer la clé, puis l’expérience de comparaison sur 5002 si le profil ops est lancé. Situer le registre natif sur 5001.
5. **165 à 180 s**. Montrer les volumes et expliquer la preuve de recréation. Garder les services actifs pour les questions.

## 9. Présentation orale • environ deux minutes

« J’ai voulu vérifier qu’une autre machine puisse exécuter ReclaML avec les mêmes modèles, les mêmes règles de validation et les mêmes sources documentaires. J’ai préparé les deux artefacts approuvés à partir du projet versionné avec DVC. Je contrôle leurs empreintes avant la construction et au chargement. L’image embarque la régression logistique optimisée et l’ancien SGD, pour pouvoir revenir à la version précédente. Le dataset d’entraînement reste à l’extérieur.

Le navigateur communique avec une seule adresse locale sur le port 8080. FastAPI sert l’interface, la documentation et les prédictions. La clé est fournie au démarrage. Le conteneur travaille avec un compte non privilégié et un système de fichiers en lecture seule. La sonde ready tient compte du chargement du classifieur. J’ai testé une instance où le modèle manquait. Le serveur répondait encore, mais la sonde signalait correctement une indisponibilité.

Pour le bonus, Ollama peut fonctionner sur le Mac ou dans Docker. Dans le second mode, il partage la boucle locale du service applicatif. BGE-M3 retrouve les passages puis Qwen génère une réponse. Je peux vérifier la règle de remboursement dans la section V3. Si la question porte sur une information absente, l’assistant peut s’abstenir. En cas de panne du générateur, la classification reste disponible.

J’ai comparé les prédictions natives et conteneurisées sur huit récits synthétiques. Le classement et la recommandation de relecture concordent. La différence la plus visible concerne la première génération, environ cinq secondes sous Docker contre deux secondes et demie sur ce Mac. Enfin, j’ai recréé les conteneurs sans téléchargement. Les volumes conservaient les modèles et la nouvelle requête a produit une réponse documentée. »

## 10. Quinze questions possibles du jury

1. **Que garantit une image ?** Elle fixe ici Python, les dépendances et les modèles. Les ressources matérielles et les volumes restent propres à l’hôte.
2. **Que fait Compose ?** Il décrit les services, réseaux, volumes, sondes et profils, puis réconcilie cette configuration avec les conteneurs présents.
3. **Pourquoi conserver deux poids ?** Le SGD est un moyen de repli immédiat. Le modèle actif reste celui retenu sur validation.
4. **Pourquoi figer scikit-learn ?** Les objets joblib dépendent de la représentation interne de la bibliothèque utilisée lors de leur création.
5. **Le SHA-256 suffit-il pour faire confiance à joblib ?** Il identifie le contenu par rapport à un manifeste de confiance. Un fichier d’origine inconnue peut exécuter du code au chargement.
6. **Pourquoi deux sondes ?** Un serveur vivant peut avoir échoué à charger son modèle. Dans ce cas health vaut 200 et ready vaut 503.
7. **Pourquoi un relais TCP ?** Il publie l’application sur la boucle locale du Mac tout en maintenant FastAPI sur un réseau interne sans route par défaut.
8. **Pourquoi partager la boucle locale avec Ollama ?** Le service documentaire conserve la validation stricte de sa destination et n’expose aucun port supplémentaire.
9. **Que devient le cache documentaire ?** Le cache temporaire se reconstruit. Les poids coûteux à transférer restent dans un volume nommé.
10. **Comment vérifier une génération ?** Contrôler le mode rag, la recherche sémantique, le temps de génération, les faits et l’extrait de la source. L’extrait seul relève d’un autre mode.
11. **Pourquoi séparer les bases MLflow ?** Cela évite les écritures concurrentes dans le SQLite de référence. Le profil Docker importe des copies identifiées des paramètres et métriques.
12. **Pourquoi ne pas déployer DVC avec FastAPI ?** DVC prépare les binaires en amont. L’inférence lit des fichiers vérifiés et ne nécessite aucun accès au stockage d’entraînement.
13. **Comment prouver la parité ?** Comparer les mêmes entrées, métadonnées, décisions, rangs et scores sous une tolérance déclarée. Cette parité ne remesure pas la performance scientifique.
14. **Pourquoi le premier appel RAG est-il lent ?** Le serveur doit rendre résidents les deux modèles. Le calcul CPU dans la VM et la charge de la machine influencent aussi la latence.
15. **Que couvre le test hors ligne ?** Les poids et images sont déjà présents, les téléchargements sont interdits au lancement et le cœur applicatif est isolé. Un poste neuf doit d’abord être préparé.
