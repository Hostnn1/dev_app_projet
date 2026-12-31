# ReclaML — Phase 1 du 29 décembre 2026

Inventaire et lancement local sur le Mac de démonstration. Aucun réentraînement ni changement du code de l’application. Les empreintes du ZIP, du modèle et des résultats sont restées identiques avant et après le lancement.

## Contrôles effectués

| Contrôle | Résultat observé |
|---|---|
| Application | Python 3.14.5 et scikit-learn 1.9.0. Les 9 versions de `requirements.txt` sont respectées. `pip check` ne signale aucun conflit. |
| Outils | Git 2.56.1, Codex CLI 0.179.0, Node.js 22.24.0, Python 3.11.18 disponible pour les futurs outils MLOps. Dépôt Git local sans commit. |
| Archive | `scripts/import_data.py` confirme l’empreinte attendue. Le ZIP contient une seule entrée, `rows.csv`. Contrôle CRC réussi. Aucun recomptage des lignes. |
| Modèle | Empreinte conforme à `reports/results.json`. Version servie `c59f63846f98`. TF-IDF à 17 523 variables et SGDClassifier à perte logistique, 8 familles. |
| Tests | 13 tests Python réussis. Syntaxe de `web/app.js` valide. Les tests du générateur utilisent des simulations. |
| Serveur | Écoute sur 127.0.0.1 uniquement. HTTP 200 pour /health, /, les deux ressources JS et CSS, /docs et /openapi.json. Contrôles HTTP sans validation visuelle. |
| Prédiction réelle | Sur l’exemple fictif de l’interface, HTTP 401 sans clé puis 200 avec clé. Prêt immobilier 97,7 %, Dossier de crédit 1,9 %, Recouvrement 0,1 %. Scores indicatifs, non calibrés. |
| Assistant réel | Pour la question de remboursement, mode `extrait` avec la section V3 des CGV fictives. Le délai est de 7 jours ouvrés après approbation écrite. |

Les résultats de référence indiquent 84,03 % d’exactitude et 81,68 % de F1 macro sur 18 000 exemples de test. Ces métriques ne sont pas recalculées en phase 1.

## Limites et blocages

- Ollama 0.40.21 répond localement. Le modèle demandé `qwen2.5:3b` ne figure pas dans la liste locale. Aucune génération réelle validée.
- Docker CLI 29.10.2 et Compose v5.8.1 sont installés. La connexion au moteur Docker échoue car le socket local est absent. Le lancement Python fonctionne indépendamment.
- Starlette signale que l’utilisation de `httpx` avec `TestClient` est dépréciée. Aucun échec de test.
- Les fichiers de configuration MLflow et DVC et le rapport PDF initial sont présents. Les outils MLOps, le déploiement conteneurisé et le contenu du PDF restent à vérifier dans les phases prévues.

## Refaire les contrôles depuis la racine

Les deux fichiers de référence doivent être présents avant le lancement. Le lanceur peut déclencher un entraînement si l’un manque. Exécuter ce bloc uniquement si le port 8000 est libre.

```bash
python3 -m pip check
python3 scripts/import_data.py
python3 -m unittest discover -v
node --check web/app.js
test -s models/classifier.joblib && test -s reports/results.json && bash scripts/start.sh
```

Dans un deuxième terminal à la racine du projet, vérifier le serveur actif.

```bash
curl -fsS http://127.0.0.1:8000/health
python3 scripts/smoke.py
```

Ouvrir l’interface sur http://127.0.0.1:8000, coller la clé dans le champ masqué avec Cmd+V, puis sélectionner **Insérer un exemple** et **Classer la réclamation**. Pour un lancement en terminal, Ctrl+C arrête le serveur.
