# ReclaML — Guide de l’interface

EMSI Casablanca · Walid Faddol et Imane Bellghzal · Sujet 5 · Phase 5

## Lancer la démonstration

Depuis la racine du projet, avec Python 3.14 et les artefacts locaux de la phase 3, lancer le serveur.

```bash
bash scripts/start.sh
```

Ouvrir [ReclaML](http://127.0.0.1:8000). Sur Mac, le lanceur copie par défaut la clé locale. Dans le champ masqué, utiliser **Cmd + V**, puis **Se connecter**. Si le serveur tourne déjà avec sa configuration locale par défaut, recopier la clé sans l’afficher.

```bash
.venv-api/bin/python -c 'from src.config import Settings; print(Settings.load().key,end="")' | pbcopy
```

Sur un autre poste, coller la clé de l’environnement qui a lancé le serveur. Ne pas la projeter, l’enregistrer dans le navigateur ou ouvrir les en-têtes réseau devant le public. Remplacer le contenu du presse-papiers après utilisation. Pour arrêter le serveur, utiliser **Ctrl + C** dans son terminal.

L’accès est celui d’une démonstration locale à clé partagée. Après validation par `GET /api/v1/model/info` et lecture de `GET /api/v1/categories`, la clé reste dans le client JavaScript de cet onglet. L’icône de sortie en bas de la barre latérale et la page Paramètres permettent de fermer la session. **Changer la clé** ferme la session pour en utiliser une autre. La rotation côté serveur est une opération distincte décrite dans le [guide API](API.md).

## Navigation et durée de vie des données

Les sept pages utilisent des fragments d’URL sans contenu client. Les boutons précédent et suivant préservent l’état en mémoire. Le bouton en haut à gauche réduit la barre latérale ou ouvre le menu mobile. Le clavier permet de naviguer avec Tab, de valider avec Entrée et de fermer les dialogues avec Échap. Les préférences comprennent les thèmes clair, sombre et système. Les animations suivent la préférence de réduction du mouvement.

L’historique, les brouillons, les résultats et les conversations sont temporaires. Ils disparaissent à la déconnexion, au rechargement ou en quittant l’application. Seul le thème est conservé dans `localStorage`. Les fichiers téléchargés et les éléments copiés dans le presse-papiers restent sous la responsabilité de l’utilisateur. Aucune suppression du navigateur n’efface ces copies.

## Parcours de classement

1. Dans **Classification**, choisir **Insérer un exemple**, puis **Prêt immobilier**. Sélectionner **Classer la réclamation**. Les huit exemples sont fictifs.
2. Lire les trois scores de l’API. Le service compare huit familles, donc les trois premières ne couvrent pas forcément 100 %. Déplier la ligne de temps pour consulter l’identifiant de requête.
3. Tester le récit synthétique ambigu suivant.

> There is a problem with my payment and my bank account.

Une relecture est recommandée si le score principal est strictement inférieur au seuil de l’API. Cette indication ne crée aucune tâche chez un opérateur. Les scores restent indicatifs, sans garantie de classement correct.

La saisie attend de l’anglais. Le serveur ne détecte pas la langue. La version 1 accepte actuellement de 15 à 10 000 caractères après retrait des espaces extérieurs. Il faut aussi 15 caractères nettoyés et deux variables reconnues par le vectoriseur. Les erreurs s’affichent sans tronquer la saisie. Une modification du texte invalide le résultat courant.

### Classification par lot

Télécharger le [CSV de huit récits fictifs](../web/exemple.csv) ou utiliser **Modèle CSV** dans la page. Glisser le fichier sur la zone d’importation ou la sélectionner au clavier. Vérifier les lignes et retirer ou corriger les récits avant **Classer le lot**. Un import réussi remplace la prévisualisation après confirmation si elle contient déjà un texte. On peut également ajouter les récits manuellement.

- Utiliser une seule colonne de récit intitulée `text` ou `Consumer complaint narrative`. Les autres colonnes éventuelles restent locales et sont ignorées.
- Encodages reconnus — UTF-8 avec ou sans BOM, UTF-16 avec BOM et repli Windows-1252. Le repli ne garantit pas la détection d’un encodage arbitraire.
- Séparateurs possibles — virgule, point-virgule, tabulation. Entourer les champs contenant des séparateurs ou des retours à la ligne de guillemets doubles. Doubler un guillemet littéral.
- Le navigateur limite le fichier au plafond du corps HTTP, actuellement 512 Kio. Il vérifie séparément les octets du JSON UTF-8 et le nombre de récits, de 1 à 10. Un fichier n’est jamais envoyé automatiquement. Un envoi réussi est une requête unique, avec résultats dans l’ordre des lignes.
- Un récit invalide entraîne le refus du lot entier. Aucun fractionnement ou nouvel essai automatique ne consomme le quota.
- L’export CSV écrit le texte complet, la date UTC, le résultat, le seuil et les identifiants. Le fichier UTF-8 avec BOM contient des cellules entre guillemets. Les valeurs susceptibles de déclencher une formule sont préfixées par une apostrophe. En démonstration, utiliser uniquement des récits synthétiques.

### Historique et tableau de bord

L’historique rassemble les classifications individuelles et par lot, en heure locale. La recherche porte sur le récit et sa famille. Le tri et les filtres s’appliquent avant la pagination par dix. L’export couvre toutes les lignes filtrées, y compris les pages suivantes. La suppression des résultats et l’effacement complet demandent une confirmation et mettent à jour le tableau de bord.

La moyenne des scores porte sur les premières catégories des récits conservés. Le temps moyen utilise une seule valeur `processing_ms` par identifiant de requête encore représenté. Ce temps interne exclut le réseau et la sérialisation. L’histogramme apparaît à partir de cinq récits. Avec moins de données, les effectifs et les proportions restent visibles. Les indicateurs de session ne mesurent pas l’accuracy.

### Assistant documentaire

Les questions en français comportent de 5 à 500 caractères. Choisir une suggestion ou saisir une question, puis utiliser Entrée ou le bouton d’envoi. Maj + Entrée insère une nouvelle ligne. Ouvrir une source pour lire le document, la section, son titre et l’extrait. Pour tester l’abstention, demander « Quel est le délai de livraison ? ».

La FAQ et les conditions de vente de Noria Démo sont fictives. L’interface distingue `extrait`, `abstention` et `rag` selon le mode renvoyé. L’en-tête indique si le générateur et le modèle d’embeddings sont répertoriés localement. Utiliser le bouton d’actualisation après un changement dans Ollama. Pendant une question, l’écran distingue recherche et tentative de génération. Vérifier le badge final et déplier les références. En cas de refus de la synthèse ou de modèle absent, le texte peut être un extrait direct. Voir [les parcours illustrés](../reports/phase6_rag.md#captures-chrome). Le serveur reçoit uniquement la question courante. **Nouvelle conversation** conserve les échanges précédents dans le sélecteur de session. **Effacer** vide la conversation sélectionnée après confirmation.

### Performances et paramètres

La fiche active provient du service. Les sections de validation et de test historique sont des résultats gelés, même si le serveur est relancé en SGD. La matrice porte sur la logistique optimisée. Les lignes sont les vraies familles et les colonnes les prédictions, suivant la légende numérotée. Les valeurs sont des effectifs et la couleur représente la part au sein de la ligne.

Dans **Paramètres**, tester les sondes et l’accès protégé, changer de thème et consulter les limites. Les indicateurs indiquent le dernier contrôle. Le service ne fait pas l’objet d’un sondage permanent. Les informations de débit proviennent du contrat OpenAPI. Un refus 429 bloque le groupe concerné pendant la période indiquée par `Retry-After`. Réessayer ensuite manuellement. Si le modèle est indisponible, vérifier [la disponibilité](http://127.0.0.1:8000/ready) et consulter le [guide de récupération](API.md).

## Démonstration en trois minutes

| Temps | Geste | Idée à faire passer |
|---|---|---|
| 0–20 s | Connexion masquée, tableau vide | Les compteurs sont issus de la session |
| 20–60 s | Exemple immobilier puis récit ambigu | Le top 3 et le seuil guident la relecture |
| 60–95 s | Importer le CSV, valider et classer | Huit récits fictifs, une requête |
| 95–120 s | Tableau de bord puis filtre À relire | Dix récits, trois requêtes de classement |
| 120–145 s | Question sur le remboursement, ouvrir V3 | Mode réel, approbation écrite et extrait vérifiable |
| 145–170 s | Performances, matrice, seuil | Distinguer validation, test réutilisé et score individuel |
| 170–180 s | Thème sombre, déconnexion | Fin de la session temporaire |

Le [rapport de phase 5](../reports/phase5_ui.md) décrit les vérifications et les limites de portabilité.
