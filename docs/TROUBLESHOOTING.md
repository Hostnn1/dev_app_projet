# Diagnostic de la livraison

Commencer par `docker compose --profile "*" ps -a` depuis le même dossier et avec les mêmes variables que lors du lancement. Ne jamais joindre de clé, de capture de Swagger autorisé ou de configuration privée à une demande d’aide.

| Symptôme | Action |
|---|---|
| Docker ne répond pas | Ouvrir Docker Desktop et attendre que `docker version` affiche le serveur. Choisir les conteneurs Linux. |
| Image absente, denied ou manifest unknown | Avant publication, retirer `RECLAML_IMAGE` et [construire localement](../DEMARRAGE_RAPIDE.md). Après publication vérifier propriétaire, tag, architecture et lecture GHCR. |
| Ports déjà pris | Définir `RECLAML_PORT` et `RECLAML_TRACK_PORT` dans `.env`, puis relancer `up -d`. Ne pas arrêter un autre projet. |
| Échec de pip ou du registre | Vérifier accès Internet et espace disque. Réessayer le build avec les versions fixées. Ne pas remplacer scikit-learn. |
| Un service est Exited (0) | État normal pour les tâches ponctuelles. Pour un code différent, cibler le service avec `docker compose --profile "*" logs --tail 15 NOM`. |
| 401 | Recopier la clé du conteneur app, sans préfixe. Le mode natif utilise une clé différente. |
| 422 ou 413 | Utiliser un récit anglais exploitable de 10 000 caractères maximum, 1 à 10 récits par lot, 512 Kio maximum par requête. |
| 429 | Respecter Retry-After. Les quotas sont en mémoire par processus. |
| 503 ou sonde en échec | Vérifier `/ready`, la version et les empreintes. Revenir au tag approuvé et reconstruire. |
| L’assistant ne génère pas | Vérifier la fin du téléchargement, les codes de sortie de fetch et verify-weights puis lancer la sonde avec `--rag`. Une abstention peut être volontaire. Si l’un des manifestes a changé, identifier la révision et conserver le contrôle SHA-256. |
| MLflow vide | Attendre la fin de import-metrics et consulter Experiments sur le port 5002. La copie n’inclut pas le registre natif. |
| DVC signale des objets manquants | Les pointeurs seuls ne contiennent pas les données. La classification autonome ne dépend pas du stockage de recherche. |

Les réseaux lents peuvent interrompre les téléchargements. Relancer la commande complète pour reprendre avec le même volume. Si le réseau bloque le registre Ollama, utiliser le mode minimal. Ne jamais désactiver les vérifications TLS ou l’authentification.
