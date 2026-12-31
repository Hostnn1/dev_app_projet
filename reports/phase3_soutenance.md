# ReclaML · Fiche de soutenance de la phase 3

**Walid Faddol · EMSI Casablanca · 5ème année ingénieur IA et Data**

## Proposition d’intervention orale · 1 à 2 minutes

« Notre objectif est de diriger une réclamation en anglais vers le bon service à partir du récit seul. J’ai commencé par reconstruire l’échantillon de 120 000 textes et vérifier qu’aucun texte normalisé ne se retrouvait dans deux ensembles.

Sur 84 000 exemples d’entraînement, j’ai comparé six algorithmes avec le même TF-IDF. Le choix de la métrique est important. La famille la plus fréquente est presque quinze fois plus représentée que la moins fréquente. J’ai donc privilégié le F1 macro, qui donne le même poids à chacune des huit familles.

J’ai ensuite testé la pondération des classes et trois familles de modèles en validation croisée. À chaque pli, le programme réapprend le vocabulaire sans les documents du pli évalué. La régression logistique avec unigrammes et bigrammes arrive en tête sur la validation avec 82,11 % de F1 macro.

J’ai figé ce choix avant de consulter le test historique. Le candidat y atteint 82,05 % de F1 macro, contre 81,68 % pour le SGD initial. Il classe correctement 80 réclamations supplémentaires sur 18 000. Le gain reste modeste et le test avait déjà servi pour la première version.

La matrice normalisée révèle une limite concrète. Environ un transfert sur cinq est dirigé vers les comptes bancaires. Je recommande donc un essai contrôlé du candidat, avec relecture humaine des cas incertains. Le modèle initial reste en service. »

## Dix questions possibles du jury

1. **Pourquoi ne pas utiliser toutes les lignes du CSV ?** Sur 1 282 355 lignes, 898 791 n’ont aucun récit et 358 785 textes restent admissibles après filtrage. Le plafond de 120 000 limite le coût local. La stratification préserve les proportions, sans corriger le biais de disponibilité du texte.
2. **Pourquoi le F1 macro ?** La moyenne des huit F1 valorise autant les transferts que les dossiers de crédit. Une accuracy élevée peut masquer un mauvais rappel minoritaire.
3. **Comment évitez-vous une fuite liée au TF-IDF ?** Seuls les textes d’entraînement déterminent le vocabulaire et l’IDF. Les pipelines réapprennent ces deux éléments dans chaque pli. Les empreintes permettent de contrôler les partitions reconstruites.
4. **Que gagne-t-on avec les bigrammes ?** Ils différencient des expressions comme « credit card » et « credit report ». Leur ajout seul n’a pas amélioré le SGD standard. Les meilleurs profils modifient aussi la régularisation et le filtrage.
5. **Pourquoi une matrice creuse ?** Seules 0,51 % des composantes de la matrice initiale sont non nulles. Le stockage CSR conserve les valeurs utiles, leurs positions et les débuts des lignes.
6. **Quelle différence entre C et α ?** Pour la régression logistique et LinearSVC, augmenter C réduit la régularisation relative. Pour SGD, augmenter α renforce la pénalité.
7. **Pourquoi écarter une pondération systématique et SMOTE ?** La pondération peut augmenter le rappel et dégrader la précision. SMOTE interpolerait des vecteurs de textes de grande dimension, sans garantie de cohérence linguistique. Son effet n’a pas été mesuré.
8. **Pourquoi calibrer LinearSVC ?** Une marge indique la position relative à une frontière. Des sigmoïdes apprises sur des marges hors pli donnent des scores probabilistes utilisables pour les trois suggestions de l’API.
9. **Le gain est-il certain ?** Le bootstrap apparié sur validation suggère un gain positif, mais il ne corrige pas la sélection parmi de multiples essais. Le test réutilisé ne remplace pas une cohorte externe ou temporelle.
10. **Pourquoi conserver le modèle en service ?** Le candidat gagne 0,37 point de F1 macro au test, mais son fichier est plus volumineux et le F1 baisse pour trois familles. Il faut mesurer le coût complet et valider les seuils avant un remplacement.

## Figures à montrer

- [Effet de la pondération](figures/phase3/09_minoritaires.png)
- [Comparaison avant et après optimisation](figures/phase3/08_optimisation.png)
- [Matrice de confusion normalisée](figures/phase3/06_confusion_normalisee.png)
- [Rapport scientifique complet](phase3_ml.md)
