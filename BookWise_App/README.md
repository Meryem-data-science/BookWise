# BookWise

Application Streamlit de découverte de livres en français. Le catalogue Goodbooks-10k, les recommandations et le laboratoire utilisent les ressources scientifiques déjà présentes dans le dépôt.

## Lancer l’application

Depuis la racine du dépôt, avec Python 3.12.

**Linux et macOS**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r BookWise_App/requirements.txt
streamlit run BookWise_App/app.py
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r BookWise_App\requirements.txt
.\.venv\Scripts\python.exe -m streamlit run BookWise_App\app.py
```

Ouvrez l’adresse affichée par Streamlit, généralement `http://localhost:8501`.

## Parcours

- **Explorer** recherche par titre, auteur ou ISBN, avec filtres et pagination.
- **Mes préférences** propose de sélectionner des genres, au moins cinq livres si possible, puis d’attribuer des notes.
- **Pour vous** affiche le Top 5, 10 ou 20 avec la stratégie et les raisons pour chaque livre.
- **Ma bibliothèque** rassemble les favoris, les livres à lire, en cours, lus et évalués. La fiche livre permet de modifier les notes et les statuts.
- **Laboratoire** compare les sept approches étudiées. Les variantes SVD et NMF proposées au laboratoire sont les variantes Ranking.
- **Performances** reprend les résultats originaux au format CSV et JSON.

Le classement du nouveau lecteur utilise la popularité ou la configuration Cold Start selon ses choix. Dans le laboratoire, le profil historique n° 1 permet de montrer l’hybride et ses quatre contributions. La configuration de cet hybride provient de `hybrid_final/`.

## Modèles SVD et NMF

Les deux modèles Ranking sont optionnels pour la démo. Sous Linux et Windows, dans l’environnement de l’application, installez PyTorch CPU. Sous macOS, utilisez la distribution PyPI standard avec `python -m pip install torch==2.8.0`.

```bash
python -m pip install --index-url https://download.pytorch.org/whl/cpu "torch==2.8.0+cpu"
python BookWise_App/scripts/verify_resources.py --factors
```

Le moteur utilise la matrice TF-IDF existante. Le fichier `feature_vectorizers.joblib`, créé avec scikit-learn 1.6.1, peut être inspecté séparément dans un environnement de cette version avec Joblib. Le chargement d’un fichier Joblib doit se limiter aux artefacts de confiance.

## Profils et stockage

Les préférences et la bibliothèque sont enregistrées dans `BookWise_App/.local/` par défaut. Pour choisir un emplacement persistant, définissez `BOOKWISE_DATA_DIR` avant le lancement. Le code privé accessible dans **Mon profil → Retrouver mon profil** permet de retrouver les données SQLite d’un profil après fermeture. Pour une démonstration publique, les profils restent des profils locaux accessibles par code. Toute personne ayant le code peut reprendre le profil. Un redémarrage d’hébergement avec stockage temporaire peut effacer la base.

## Couvertures

Le registre initial contient un lot contrôlé sur Goodreads. Le catalogue vérifie de petits lots à la demande, et la fiche peut consulter Open Library à partir de l’ISBN. Les recommandations affichées prennent les premières couvertures vérifiées dans l’ordre du classement original. Sur une sélection avec moins de couvertures que le Top demandé, le site affiche le total disponible. Une image indisponible dans le catalogue laisse le livre consultable.

Pour préparer une relance hors ligne, vérifiez et mettez en cache un lot ciblé pendant que le réseau est disponible. Respectez les conditions des fournisseurs et les droits associés aux couvertures. Le cache d’image local est exclu de Git.

```bash
python BookWise_App/scripts/verify_covers.py 1 2 3 4 5 7 13 17 20 35 52 66 115 --open-library --cache-images
python BookWise_App/scripts/verify_covers.py --search "The Hobbit" --limit 5
```

## Vérification

```bash
python -m pip install -r BookWise_App/requirements-dev.txt
python BookWise_App/scripts/verify_resources.py
python -m pytest -q BookWise_App/tests
```

Les tests SVD et NMF se lancent lorsque PyTorch est installé. Voir le [journal de validation](documentation/test_results.md) et le [scénario de soutenance](documentation/demo_scenario.md).

## Déploiement manuel sur Streamlit Community Cloud

Dans Community Cloud, choisissez le dépôt, la branche souhaitée, le point d’entrée `BookWise_App/app.py` et Python 3.12. Le fichier `BookWise_App/requirements.txt` est à côté du point d’entrée. Pour proposer SVD et NMF sur l’hébergement, prévoyez les dépendances CPU adaptées à sa plateforme. Pour conserver les profils entre reconstructions, utilisez un volume persistant ou adaptez le service SQLite.

En cas de ressource manquante, clonez le dépôt complet puis lancez `verify_resources.py`. Si une couverture échoue, vérifiez le registre local et relancez une vérification ciblée. Modifiez `team.json` pour renseigner les noms dans **À propos**.

Source et licence du catalogue. [Goodbooks-10k, CC BY-SA 4.0](https://github.com/zygmuntz/goodbooks-10k)
