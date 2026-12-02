# Journal de validation

Environnement utilisé le 29 novembre 2026. Linux, Python 3.12, dépendances épinglées et PyTorch 2.8.0 CPU pour le laboratoire.

| Contrôle | Résultat observé |
| --- | --- |
| Manifeste des ressources hybrides et mappings des dossiers d’origine | Empreintes, dimensions et identifiants conformes |
| Références de classement | 5 sur 5, dans l’ordre exact et avant le filtre des couvertures |
| Tests automatisés | 28 réussis, dont les parcours Streamlit AppTest |
| User-Based, Item-Based, SVD et NMF Ranking | Prédictions contrôlées sur cinq profils par méthode, contre les valeurs Test sauvegardées |
| Démarrage Streamlit en local | HTTP 200 sur la page et le point de contrôle de santé |
| Couvertures | Lot initial de 85 couvertures vérifiées, 10 encore à vérifier. Test réel de cache sur trois images, dont une alternative ISBN Open Library |
| Joblib | Quatre vectoriseurs ouverts dans un environnement séparé avec scikit-learn 1.6.1 et Joblib 1.4.2 |

Le script de vérification a mesuré environ 0,43 s pour lire et valider les ressources, 0,23 s pour le premier classement hybride historique et 1 à 5 ms pour les quatre classements Cold Start de référence. La première requête de santé du serveur a répondu après environ 0,85 s. Ces mesures ne comprennent pas le rendu dans un navigateur.

Les tests ont également couvert la sélection de 0, 1, 3, 5 ou 10 livres, les profils sans note positive, la fusion normalisée, les filtres, les Top 5/10/20, la pagination, les fiches, les notes, les favoris, la récupération des profils, les graphiques et les erreurs de couverture.

## Vérifications restantes

L’aperçu navigateur n’a pas été accessible, car le relais a expiré à l’ouverture du port. Les captures d’écran et la vérification visuelle du responsive restent à faire. Streamlit AppTest vérifie les interactions et les éléments rendus par le script. La disponibilité de toutes les couvertures des 10 000 livres n’a pas été auditée, afin de limiter les appels aux fournisseurs.
