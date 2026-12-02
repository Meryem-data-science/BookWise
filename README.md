# BookWise

BookWise est un projet académique de **recommandation personnalisée de livres**. Il compare sept approches sur le jeu de données Goodbooks-10k et propose une application Streamlit pour explorer le catalogue, préciser ses goûts et comprendre les recommandations.

![Illustration BookWise, un livre ouvert éclairé en vert](BookWise_App/assets/brand/hero.webp)

## Fonctionnalités

- Rechercher un livre par titre, auteur ou ISBN et filtrer le catalogue.
- Choisir des genres et des livres appréciés pour obtenir un Top 5, 10 ou 20 personnalisé.
- Gérer ses favoris, ses notes et ses lectures dans une bibliothèque locale.
- Comparer les modèles dans le laboratoire et consulter leurs résultats sur Validation et Test.

## Données et méthodes

**Goodbooks-10k** contient 10 000 livres, 53 424 profils historiques et 5 976 479 notes de 1 à 5. Les profils appartiennent au jeu de données. [Source et licence CC BY-SA 4.0](https://github.com/zygmuntz/goodbooks-10k)

Le projet compare la popularité, User-Based KNN, Item-Based KNN, SVD, NMF, le filtrage par contenu et le filtrage hybride. Pour un lecteur historique, le modèle final écarte les livres déjà notés dans le jeu d’entraînement, normalise les scores des livres candidats par Min-Max pour chaque composante et combine quatre signaux.

| Composante | Poids |
| --- | ---: |
| User-Based KNN | 35 % |
| Filtrage par contenu | 35 % |
| Item-Based KNN | 20 % |
| Popularité | 10 % |

Pour un nouveau lecteur, des livres appréciés ou des genres préférés permettent de personnaliser le classement. En l’absence de préférences, BookWise recommande les livres populaires.

## Résultats sur le jeu de Test

Les modèles sont entraînés sur Train, réglés sur Validation, puis évalués sur Test. Les métriques de classement sont calculées sur un échantillon de 2 000 profils pour chaque jeu évalué. Une note réelle d’au moins 4 définit un livre pertinent.

| Top 10 | Precision@10 | Recall@10 | NDCG@10 |
| --- | ---: | ---: | ---: |
| User-Based KNN | 9,02 % | 12,20 % | 0,1300 |
| Hybride final | **11,47 %** | **15,61 %** | **0,1637** |

Le meilleur RMSE de prédiction de notes sur Test est de **0,8092**, obtenu par la variante **SVD Rating**. Les résultats de classement sont mesurés hors ligne sur des notes historiques. [Résultats complets](BookWise_Final_Evaluation/presentation_table.csv)

## Lancer BookWise

Utilisez **Python 3.12** et **Git**. Clonez le dépôt si vous ne l’avez pas déjà.

```bash
git clone https://github.com/Meryem-data-science/BookWise.git
cd BookWise
```

Si le dossier `BookWise_App/` est absent, récupérez la branche de l’application.

```bash
git fetch origin
git switch feature/bookwise-streamlit-app
```

**Windows**

```powershell
py -3.12 -m pip install -r BookWise_App/requirements.txt
py -3.12 -m streamlit run BookWise_App/app.py
```

**Linux et macOS**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r BookWise_App/requirements.txt
python -m streamlit run BookWise_App/app.py
```

Ouvrez **http://localhost:8501**. Pour un premier essai, cherchez *The Hobbit*, choisissez des genres dans **Mes préférences**, puis consultez **Pour vous**. [Guide de l’application, des tests et du déploiement](BookWise_App/README.md)

## Structure du projet

| Chemin | Contenu |
| --- | --- |
| [BookWise.ipynb](BookWise.ipynb) | Préparation des données, expérimentation et évaluation |
| [bookwise_data/](bookwise_data/) | Catalogue, évaluations et correspondances d’identifiants |
| [hybrid_final/](hybrid_final/) | Ressources, pondérations et configuration de l’hybride |
| [BookWise_Final_Evaluation/](BookWise_Final_Evaluation/) | Résultats et protocole d’évaluation |
| [BookWise_App/](BookWise_App/) | Interface Streamlit, moteur de recommandation et tests |

Le projet utilise notamment **Python**, **pandas**, **NumPy**, **SciPy**, **scikit-learn**, **PyTorch**, **Streamlit**, **Plotly** et **SQLite**.
