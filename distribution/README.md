# Modèles approuvés et diffusion

Les copies de distribution sont des fichiers Git ordinaires. L’image les installe sous les chemins du registre de l’API. Les originaux de travail, sous `models/`, restent sous le contrôle des [pointeurs DVC](../models/). Ne pas ajouter ces chemins avec Git.

| Fichier | Octets | Rôle |
|---|---:|---|
| `candidate.joblib` | 6 688 783 | Régression logistique, version 32df0cd2539f, 90 000 unigrammes et bigrammes |
| `classifier.joblib` | 1 286 850 | SGD historique, version c59f63846f98, 17 523 unigrammes |

[Manifeste SHA-256](../deploy/models.sha256) · [Registre fermé](../src/ml_service.py). L’empreinte est vérifiée pendant la construction avant la première désérialisation, puis au chargement des octets. Ne charger que des fichiers provenant d’une révision authentifiée. Un fichier joblib inconnu peut exécuter du code. Un manifeste obtenu avec une image altérée ne prouve pas à lui seul la provenance.

La vérification préalable peut se faire par `bash scripts/docker_models.sh` ou `python3 scripts/release_check.py`. Pour le mode natif, `python3 scripts/release_check.py --install` copie les binaires vers les chemins attendus et refuse un fichier existant divergent. La copie du candidat seule ne reconstitue pas tout le répertoire DVC de phase 3.

## Provenance et droits

Les deux paires vectoriseur/classifieur ont été ajustées pour ce projet sur la [copie Kaggle](https://www.kaggle.com/datasets/selener/consumer-complaint-database) des [réclamations publiées par le CFPB](https://www.consumerfinance.gov/complaint/data-use/). La métadonnée de licence du jeu Kaggle indique « U.S. Government Works ». Le corpus et les récits ne sont pas redistribués. Le vocabulaire statistique peut contenir des noms isolés. Cette mention de provenance ne vaut pas autorisation générale de redistribution des textes de tiers, des modèles ou de l’ensemble des livrables. Avant toute publication, faire confirmer par les auteurs et l’établissement les droits sur les modèles, le code, les documents et les visuels. Aucun choix de licence générale n’a été fait.

Les notices [DM Sans](../web/LICENSE-font.txt) et [Lucide](../web/LICENSE-icons.txt) accompagnent les ressources. Les bibliothèques Python conservent leurs notices dans les distributions installées. Leurs [versions Linux](../deploy/constraints.txt) sont figées. Les modèles [BGE-M3](https://ollama.com/library/bge-m3) et [Qwen2.5 3B](https://ollama.com/library/qwen2.5:3b) sont téléchargés séparément auprès d’Ollama et restent soumis à leurs propres conditions. Aucun poids de ces deux modèles ne figure dans Git ou dans l’image de classification.
