# Assistant documentaire local de ReclaML

**EMSI Casablanca · Sujet 5 · Phase 6**
Noria Démo est une entreprise fictive. La base ne décrit aucun service réel. Saisir uniquement des questions pédagogiques en français, sans coordonnées ni données de paiement. Les récits anglais du classifieur restent séparés du service documentaire.

[Résultats et limites](../reports/phase6_rag.md) · [Notebook exécuté](../notebooks/03_RAG_Assistant_Evaluation.ipynb) · [API v1](API.md) · [Interface](INTERFACE.md)

## Démarrer sur le Mac

Depuis la racine de ReclaML, ouvrir l’application Ollama et attendre que le registre local réponde. Une instance en cours suffit.

```bash
open -a Ollama
ollama list
```

Les deux modèles sont déjà présents sur la machine de démonstration. Sur une autre machine, télécharger uniquement les modèles manquants depuis les fiches officielles [Qwen2.5 3B](https://ollama.com/library/qwen2.5:3b) et [BGE-M3](https://ollama.com/library/bge-m3). Les tags peuvent évoluer. Comparer les empreintes complètes avec [les mesures enregistrées](../reports/phase6_models.json).

```bash
ollama pull qwen2.5:3b
ollama pull bge-m3:latest
```

Le lancement habituel conserve la clé existante et prépare si nécessaire l’environnement Python 3.14. Il ne télécharge aucun poids Ollama. Les deux artefacts du classifieur doivent être présents aux emplacements décrits dans le README.

```bash
bash scripts/start.sh
```

Ouvrir [l’assistant](http://127.0.0.1:8000/#assistant) et coller la clé avec Cmd+V dans le champ masqué. Si le serveur fonctionne déjà, éviter de lancer une deuxième instance. Pour replacer la clé dans le presse-papiers sans affichage, utiliser cette commande complète, y compris le tube vers `pbcopy`.

```bash
.venv-api/bin/python -c 'from src.config import Settings; print(Settings.load().key,end="")' | pbcopy
open 'http://127.0.0.1:8000/#assistant'
```

Après connexion, vider le presse-papiers si nécessaire avec `printf '' | pbcopy`. La déconnexion efface les échanges temporaires de l’application. Ctrl+C dans le terminal du lanceur arrête ReclaML. Laisser tourner Ollama si d’autres applications l’utilisent.

## Préparer les contrôles

Dans un deuxième terminal à la racine, activer l’environnement existant. L’installation des dépendances de contrôle est nécessaire seulement si elles manquent. Les dépendances de l’API incluent déjà NumPy, scikit-learn et HTTPX.

```bash
source .venv-api/bin/activate
python3 -m pip install -r requirements-api-dev.txt -r requirements-eda.txt
python3 -m pip check
```

Les contrôles navigateur utilisent Chrome installé sur le Mac et Playwright. Node 22 exécute les tests du client. Pour préparer l’index et contrôler les deux modèles sans modifier les rapports, exécuter les commandes suivantes.

```bash
python3 scripts/rag_models.py index
python3 scripts/rag_models.py probe
python3 scripts/smoke.py --require-rag
python3 -m unittest tests.integration_rag -v
python3 scripts/check_rag_browser.py
```

La sonde vérifie deux embeddings et une génération en français. Le test HTTP vérifie V3 sur la route v1 et l’alias. Le contrôle Chrome utilise des serveurs de test propres avec clés éphémères. Il compare le résultat HTTP au texte affiché, puis configure localement un nom de modèle absent. Aucun modèle n’est retiré. Les captures déjà livrées restent inchangées sans l’option `--capture`. La sonde ne réécrit les mesures historiques qu’avec l’option explicite `--save`.

## Configuration et délais

Au démarrage, `Settings.load()` et `RagConfig.load()` donnent priorité à l’environnement du processus, puis au fichier privé `.env`, puis aux valeurs par défaut. Voir [le modèle de configuration sans secret](../.env.example). Conserver la ligne privée de la clé, ne jamais la publier. Redémarrer ReclaML après une modification. Le constructeur Python nu `RagConfig()` sert aux tests isolés, avec génération désactivée et recherche lexicale.

| Paramètre | Défaut de l’application | Effet |
|---|---|---|
| `RECLAML_GENERATION` | `enabled` | `disabled` conserve recherche et extraits |
| `OLLAMA_URL` | `http://127.0.0.1:11434` | Boucle locale obligatoire, port explicite |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Générateur |
| `RECLAML_EMBED_MODEL` | `bge-m3:latest` | Encodeur de passages et de questions |
| `RECLAML_SEARCH` | `semantic` | `lexical`, `semantic` ou `hybrid` |
| `RECLAML_TOP_K` | 3 | Plafond de 1 à 3 intentions et passages |
| `RECLAML_THRESHOLD_LEXICAL` | 0,20 | Seuil après normalisation lexicale |
| `RECLAML_THRESHOLD_SEMANTIC` | 0,60 | Seuil cosinus de la recherche sémantique |
| `RECLAML_THRESHOLD_HYBRID` | 0,45 | Seuil du score combiné |
| `RECLAML_TEMPERATURE` | 0 | Valeur de 0 à 1 |
| `RECLAML_EMBED_TIMEOUT` | 12 s | Budget de recherche vectorielle, plage de 1 à 30 s |
| `RECLAML_RAG_TIMEOUT` | 45 s | Budget de génération, plage de 1 à 90 s |
| `RECLAML_ASK_RPM` | 10 | Questions par fenêtre glissante de 60 s et par processus |

Utiliser un point pour les décimales dans la configuration. Le seuil documentaire est indépendant du seuil de relecture du classifieur. Chaque étape Ollama consomme un budget limité, y compris la vérification du registre. Les 8 secondes de marge portent le délai du navigateur et de la sonde HTTP à 65 secondes par défaut. En l’absence du statut, le navigateur prévoit 130 secondes pour l’assistant, ce qui couvre les réglages maximums. Les autres requêtes web gardent 20 secondes et les contrôles HTTP ordinaires 10 secondes. Le contrôle Chrome RAG utilise le délai de la configuration testée. Les tests de l’ancienne interface conservent un profil hors ligne rapide.

Pour une démonstration volontaire du mode extrait, arrêter uniquement le serveur ReclaML lancé dans son terminal puis utiliser `RECLAML_GENERATION=disabled bash scripts/start.sh`. Pour revenir à la génération, le relancer sans cette surcharge si le fichier local utilise le réglage par défaut.

## Traitement et provenance

1. FastAPI valide l’authentification, le quota et la question seule de 5 à 500 caractères. Les contrôles de contenu et de taille de l’API v1 continuent de s’appliquer.
2. [Le chargeur](../src/rag_index.py) lit [FAQ.md](../knowledge/FAQ.md) et [CGV.md](../knowledge/CGV.md) au démarrage. Chaque en-tête suit le format `## F1 | Titre` ou `## V1 | Titre`. Les identifiants et titres doivent être uniques, les numéros consécutifs et les renvois F/V connus. Le contrôle protège les références initiales et deux éléments essentiels de V3. Une relecture éditoriale reste nécessaire pour la cohérence de fond.
3. Jusqu’à 850 caractères, le corps reste entier. Au-delà, on coupe après la dernière phrase disponible, puis au dernier espace ou à la limite stricte. Le passage garde son identifiant (par exemple `V3.1`), le document, sa section, son titre, son texte et l’empreinte SHA-256 du fichier original.
4. L’index dense porte sur le titre et le corps, séparés par un saut de ligne. [Ollama embed](https://docs.ollama.com/api/embed) reçoit les textes sans troncature. Les sorties sont finies, non nulles et normalisées en float32. BGE-M3 produit 1 024 dimensions. La signature inclut version de préparation, limite de découpage, passages, données préparées, nom et digest du modèle. Le cache NPZ sous `.rag-cache/` utilise une somme de contrôle, un chargement sans pickle et une écriture atomique. Le processus réutilise la matrice et vérifie le digest du modèle. Aucun cache de questions. Après modification du corpus ou de la préparation, incrémenter la version si l’algorithme change, vérifier avec `index` puis redémarrer le serveur pour relire les documents.
5. [La recherche](../src/retrieval.py) partage les règles de découpage des intentions et de refus. TF-IDF traite accents, synonymes, unigrammes et bigrammes, avec deux occurrences du titre. Le moteur sémantique utilise le produit scalaire des vecteurs unitaires, borné entre 0 et 1. L’hybride applique 70 % de sémantique et 30 % de lexical. La recherche est exhaustive. Les rangs par intention sont entrelacés, puis dédoublonnés. Le contexte utilise le premier passage de chaque intention reconnue, tous au-dessus du seuil. Un trop grand nombre d’intentions entraîne un refus. Sur une question simple, le plafond de trois ne force pas à joindre trois règles.
6. Des filtres communs contrôlent les demandes génériques, des facettes non documentées et certaines tentatives de modification des consignes. En cas d’échec des embeddings, le moteur reprend TF-IDF avec son propre seuil. Un rejet invite à préciser la demande. Les trois motifs de refus sont distingués dans l’évaluation par annotation, sans prétendre que le serveur sait toujours en diagnostiquer la cause.
7. [Le générateur](../src/rag.py) met les consignes dans `system`, la question et les extraits dans un objet JSON séparé. [Ollama generate](https://docs.ollama.com/api/generate) utilise une sortie structurée, une graine de 42, 2 048 jetons de contexte et au plus 190 jetons générés. Les codes autorisés sont limités aux sections retenues. La réponse est vérifiée avant affichage. L’API reconstruit les références à partir des documents.
8. Les contrôles vérifient notamment l’ensemble des sections, les nombres et unités, certaines dates, l’approbation écrite et le délai de V3, les conditions sensibles de F2, F4, V1 et V5, la présence de vocabulaire partagé et l’absence de copie directe détectée. Ils restent heuristiques. Une synthèse peut malgré tout extrapoler. Les originaux restent consultables.

## Contrat, progression et confidentialité

`GET /api/v1/assistant/status` exige la clé et partage le quota des métadonnées. Le statut décrit la présence des modèles dans le registre et leur activation. Il ne prédit pas le succès du prochain appel. L’écran le réutilise pendant 30 secondes et propose une actualisation manuelle. Les contrôles HTTP d’Ollama utilisent la boucle locale sans proxy d’environnement ni redirection. Les entrées de registre déclarées distantes sont exclues.

`POST /api/v1/ask` et l’alias `/ask` partagent le même quota. Seule la question courante est envoyée. Le mode JSON reste disponible, le navigateur utilise des événements NDJSON décrits dans [le contrat API](API.md). L’événement de génération annonce une tentative. Vérifier le mode final.

| Mode | Action du serveur | Vérification à faire |
|---|---|---|
| `rag` | Restituer la synthèse locale après contrôles | Comparer chaque fait à l’extrait déplié |
| `extrait` | Restituer le texte original si la génération est désactivée, indisponible ou rejetée | Vérifier que l’article répond réellement à la demande |
| `abstention` | Demander une précision, sans citation, si la sélection échoue ou si le modèle rend une réponse vide | Reformuler ou reconnaître que le point est absent |

Les champs `method`, `fallback`, `search_ms` et `generation_ms` servent au diagnostic. Un repli peut concerner uniquement les embeddings, même si Qwen répond ensuite. La journalisation applicative exclut les questions, réponses et clés. Aucun échange de session n’est indexé. Le modèle n’a pas accès aux dossiers, comptes ou paiements réels.

## Reproduire les vérifications et l’étude

Les commandes suivantes vérifient les résultats livrés, sans relancer la campagne. Le notebook peut être exécuté intégralement sans Ollama.

```bash
source .venv-api/bin/activate
python3 scripts/verify_phase6.py
python3 -m unittest discover -v
node --check web/app.js
node --test tests/*.test.mjs
python3 scripts/check_api_browser.py
python3 scripts/check_ui.py
python3 -m jupyter lab notebooks/03_RAG_Assistant_Evaluation.ipynb
```

Pour une reproduction volontaire distincte sur la même version, conserver le répertoire de résultats original. Les deux premières commandes de mesure nécessitent Ollama. La sonde de latence nécessite aussi ReclaML sur le port 8000. L’attente observe la libération naturelle des modèles pendant au plus 370 secondes. Vérifier `resident_before` avant de qualifier la première mesure de froide.

```bash
sortie=".rag-cache/reproduction-$(date +%Y%m%d-%H%M%S)"
python3 scripts/evaluate_rag.py validate --output "$sortie"
python3 scripts/evaluate_rag.py test --output "$sortie"
python3 scripts/rag_latency.py --wait 370 --output "$sortie/latency.json"
```

La validation reproduit la sélection de référence avec le profil expérimental fixé dans le script. Le test lit délibérément le gel publié dans `reports/phase6_selection.json` et contrôle les empreintes et versions. Une modification du corpus, du code évalué ou des modèles exige une nouvelle étude avec un nouveau test réservé. Les horodatages et les temps varient. La revue qualitative porte uniquement sur les sorties publiées. Pour recréer les dix images depuis les traces originales, `python3 scripts/phase6_figures.py` réécrit uniquement les figures de phase 6.

## Démonstration guidée

- Afficher le statut puis demander « Quel est le délai de remboursement après acceptation ? ». Vérifier **Réponse générée**, déplier CGV V3 et montrer la condition écrite.
- Demander « Je veux arrêter mon forfait Plus, comment procéder ? ». Montrer la résiliation en V2.
- Demander « Combien coûte Plus et comment résilier mon abonnement ? ». Vérifier les deux références V1 et V2.
- Demander « Quel est le prix de la livraison de ma carte Plus ? ». Le système doit s’abstenir. Comparer avec le tarif de l’abonnement, qui ne documente aucune livraison.
- Montrer la [capture du secours réel](../reports/screenshots/phase6/06_secours.png) puis l’erreur T03 dans le notebook pour expliquer les limites des références.

## Variante Docker

Suivre les [profils Compose](DOCKER.md). Le téléchargement est séparé de l’inférence. La clé de l’API et les poids utilisent des volumes distincts.
