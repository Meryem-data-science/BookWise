# Architecture et audit

## Sources contrôlées

Le dépôt initial contient `BookWise.ipynb`, la préparation `bookwise_data/`, les artefacts KNN, SVD, NMF, contenu et hybride, les synthèses de la phase 7 ainsi que les exports de phase 10. Les copies d’évaluation `phase10_final/` et `BookWise_Final_Evaluation/` ont les mêmes fichiers et octets. Le tableau de bord lit cette dernière. Les dossiers intermédiaires ignorés par Git ne sont pas nécessaires à l’inférence.

| Ressource hybride | Dimensions ou rôle |
| --- | --- |
| Train | CSR 53 424 × 10 000, 4 781 045 notes |
| Graphe Item-Based | CSR 10 000 × 10 000, 199 981 coefficients |
| Contenu | CSR 10 000 × 27 978, 788 892 coefficients |
| Moyennes et popularité | 53 424 moyennes et 10 000 comptages d’entraînement |
| Mappings | Identifiants alignés avec le catalogue et les artefacts |
| Manifeste | SHA-256 des artefacts de restauration |
| Références | Cinq cas d’inférence dont un profil historique |

Les cellules 447–448 du notebook définissent les entrées KNN et contenu, 451 et 461 la normalisation et le classement, 483–494 la fusion et le Cold Start, 512 les références et 527–552 les variantes évaluées. Le manifeste hybride est celui de la validation. Les chiffres Test proviennent de l’évaluation définitive de la phase 10. Les variantes Rating et Ranking sont identifiées dans les exports.

Les couvertures et noms du brief servent à la direction visuelle. La présence d’un titre et ses métadonnées sont déterminées à partir du catalogue source.

## Flux d’inférence

`app.py` route la session vers les composants de lecture et les vues scientifiques. Les ressources et index sont chargés une fois par processus via le cache Streamlit. Le moteur utilise la matrice sparse de contenu d’origine. Les dérivées KNN nécessaires au laboratoire sont préparées au premier calcul historique. Un seul classement de préférences est mémorisé par session.

1. Pour un profil historique, le moteur exclut les livres déjà évalués dans Train. Il normalise les composantes sur les candidats restants, redistribue proportionnellement les poids si la composante contenu manque, puis fusionne.
2. Pour un nouveau lecteur, les notes explicites priment sur la sélection. Les notes 4 et 5 donnent des poids 1 et 2. Les genres et le profil de contenu contribuent chacun pour moitié lorsqu’ils sont disponibles ensemble. Sans préférence positive ni genre, la popularité prend le relais.
3. Le score décroissant, la popularité Train décroissante puis l’identifiant croissant ordonnent les candidats. Les couvertures contrôlent ensuite les livres affichables. Le laboratoire utilise le classement intégral pour illustrer le résultat scientifique, avec les scores bruts ou combinés selon la méthode.

## Stockage et contrôles

SQLite sépare les préférences, la bibliothèque et l’historique par profil. La base enregistre une empreinte du code aléatoire. Les écritures de préférences et de fiche sont transactionnelles. Le registre des couvertures est commun parce qu’il contient des métadonnées de catalogue. Les requêtes sont limitées à des hôtes de couvertures connus et vérifient le MIME, le poids et les dimensions de l’image. L’association se fait par l’identifiant d’édition Goodreads ou par ISBN. La vérification ne garantit pas le maintien de l’URL dans le temps.

Le serveur web conserve les profils dans un stockage local. Le mode de récupération est destiné à la démo et à l’utilisation locale. Un hébergement multi-instance nécessiterait un stockage partagé, des sauvegardes et une authentification adaptée.
