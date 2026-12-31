# ReclaML · Fiche de soutenance du bonus RAG

[Étude détaillée de phase 6](phase6_rag.md) · [Commandes sur le Mac](../docs/RAG.md) · [Notebook](../notebooks/03_RAG_Assistant_Evaluation.ipynb)

## Parcours à montrer au jury

| Durée | Manipulation | Preuve |
|---|---|---|
| 0–20 s | Ouvrir l’assistant déjà connecté et rappeler que Noria Démo est fictive | Le statut distingue serveur, classifieur et générateur local |
| 20–50 s | Demander « Quel est le délai de remboursement après acceptation ? » | Vérifier **Réponse générée**, puis V3, 7 jours ouvrés et approbation écrite |
| 50–75 s | Demander « Je veux arrêter mon forfait Plus, comment procéder ? » | « Arrêter mon forfait » renvoie à la résiliation en V2 |
| 75–105 s | Demander « Combien coûte Plus et comment résilier mon abonnement ? » | Les articles V1 et V2 distinguent le tarif de 30 MAD par mois et la procédure |
| 105–130 s | Demander le prix de livraison de la carte Plus | L’abstention évite de confondre abonnement et livraison |
| 130–150 s | Montrer la [capture du mode extrait](screenshots/phase6/06_secours.png) | Le générateur était absent dans une instance de contrôle isolée |
| 150–180 s | Montrer les figures 4 et 10 du notebook, puis T03 | Une référence existante peut ne pas répondre à la question |

Ne jamais projeter la clé, le terminal d’authentification ou les en-têtes. Vérifier le mode effectivement affiché à chaque requête. Si le générateur ne répond pas, présenter le secours et identifier clairement les captures de l’essai précédent.

## Proposition orale

« J’ai développé un assistant documentaire pour Noria Démo, une entreprise fictive. Il répond en français à partir de 22 questions fréquentes et de 14 articles de conditions de vente. J’ai gardé chaque règle avec ses conditions. Par exemple, pour le remboursement, le délai de sept jours ouvrés dépend d’une approbation écrite.

La recherche transforme les questions et les documents en vecteurs grâce à BGE-M3. ReclaML compare leurs directions et écarte les résultats insuffisants. Qwen rédige ensuite une synthèse locale. L’API vérifie plusieurs éléments sensibles et rattache les extraits originaux. Si la génération échoue, le lecteur voit un extrait identifié. Si les documents ne suffisent pas, l’assistant peut demander une précision.

J’ai préparé 80 questions synthétiques. La moitié a servi à choisir les paramètres et l’autre moitié au test final. Sur ce test, les trois premiers résultats du moteur sémantique contiennent toutes les sources attendues pour les 26 demandes documentées. Après filtrage, 22 ont exactement les bonnes références. Sur 14 demandes qui exigeaient un refus, 11 ont été refusées.

Le système a affiché 17 réponses générées, 9 extraits et 14 abstentions. L’erreur sur les notifications montre pourquoi il faut vérifier le contenu d’une source, même lorsqu’elle existe. »

## Quinze questions techniques

1. **Que gagne-t-on avec le RAG ?** La recherche fournit des règles vérifiables et révisables au moment de répondre. Le modèle de langage produit une formulation contextualisée.
2. **Pourquoi ne pas réentraîner le classifieur ?** Le classifieur oriente des réclamations anglaises. Le RAG répond à une question française indépendante. Leurs objectifs et leurs données diffèrent.
3. **Pourquoi découper par rubrique ?** Le délai et sa condition restent ensemble. Les passages mesurent ici 112 à 193 caractères.
4. **Pourquoi BGE-M3 ?** Cet encodeur multilingue a fourni 1 024 composantes par passage et tous les premiers résultats attendus sur les six reformulations de test.
5. **Comment calculer la proximité ?** Après normalisation L2, le produit scalaire est le cosinus. Une forte ressemblance ne garantit pas que le passage réponde à la question.
6. **Pourquoi une recherche exhaustive ?** La matrice dense ne représente que 144 Kio. Parcourir 36 passages reste simple et évite une approximation des voisins.
7. **Comment fonctionne l’hybride ?** Il attribue 70 % du score à la proximité sémantique et 30 % au signal lexical. Le poids a été fixé avant le test.
8. **Comment sélectionner le seuil ?** Sur 40 questions de validation, on maximise la moyenne des sources exactes et des refus corrects. Le seuil sémantique obtenu est 0,60.
9. **Pourquoi ne pas retenir l’hybride après ses 24/26 ?** Le test est réservé à la mesure. Les deux moteurs étaient à égalité sur validation et la règle de départage désignait le sémantique.
10. **Que distingue le rappel du Hit Rate ?** Le Hit Rate demande au moins une source correcte. Le rappel mesure la fraction des sources attendues retrouvées.
11. **Que mesure le MRR ?** La moyenne de l’inverse du rang de la première source correcte. Passer du premier au deuxième rang réduit la contribution de 1 à 0,5.
12. **Pourquoi le rappel à trois atteint-il 100 % avec seulement 22/26 décisions exactes ?** Le classement est mesuré avant les filtres. Le contexte final retient une source par intention et peut être refusé.
13. **Comment limiter les inventions ?** Le serveur restreint les codes de référence, contrôle des nombres, unités et conditions, puis fournit les originaux. Une relecture de fond reste indispensable.
14. **Comment prouver que le LLM a réellement répondu ?** La sonde exige une synthèse distincte de V3, le bon délai et une durée de génération. Chrome vérifie le mode, le flux et la source. Les tests simulés sont séparés.
15. **Quel est le principal risque restant ?** Répondre à une question proche dont la précision demandée manque. V1 donne le prix en MAD, sans préciser si un paiement en euros est possible. Une évaluation humaine indépendante doit compléter l’étude.
