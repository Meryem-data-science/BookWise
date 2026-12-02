import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import load_npz

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "BookWise_App"
MODELS = ROOT / "hybrid_final"
EVALUATION = ROOT / "BookWise_Final_Evaluation"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Resources:
    def __init__(self, directory=MODELS):
        self.hybrid = read_json(directory / "hybrid_final_config.json")
        self.cold = read_json(directory / "cold_start_config.json")
        self.knn = read_json(directory / "knn_config.json")
        self.content_config = read_json(directory / "content_config.json")
        self.train = load_npz(directory / "train_matrix.npz").tocsr()
        self.graph = load_npz(directory / "item_knn_graph.npz").tocsr()
        self.content = load_npz(directory / "content_matrix.npz").tocsr()
        self.means = np.load(directory / "user_means.npy", allow_pickle=False)
        self.counts = np.load(directory / "book_train_counts.npy", allow_pickle=False)
        with np.load(directory / "ids_mapping.npz", allow_pickle=False) as mapping:
            self.users = mapping["user_ids"]
            self.books = mapping["book_ids"]
        self.catalog = pd.read_parquet(directory / "books_final.parquet").set_index("book_id")
        self.user_index = {int(user): i for i, user in enumerate(self.users)}
        self.book_index = {int(book): i for i, book in enumerate(self.books)}
        self.genres = tuple(
            frozenset(str(genre).strip().lower() for genre in genres)
            for genres in self.catalog["genres"]
        )
        self.validate()

    def validate(self):
        users, books = self.hybrid["n_users"], self.hybrid["n_books"]
        if (
            len(self.user_index) != users or len(self.book_index) != books
            or self.train.shape != (users, books) or self.graph.shape != (books, books)
            or self.content.shape != (books, self.content_config["n_features"])
            or self.means.shape != (users,) or self.counts.shape != (books,)
            or not np.array_equal(self.catalog.index, self.books)
            or not np.array_equal(self.counts, np.bincount(self.train.indices, minlength=books))
            or set().union(*self.genres) != set(self.cold["available_genres"])
        ):
            raise ValueError("Dimensions, identifiants ou comptages incompatibles dans les ressources BookWise.")
        if not all(np.isfinite(values).all() for values in (
            self.train.data, self.graph.data, self.content.data, self.means,
        )):
            raise ValueError("Les ressources contiennent des valeurs non finies.")
        if (
            self.hybrid["normalization"] != "minmax"
            or self.hybrid["normalization_scope"] != "unseen_books"
            or self.hybrid["tie_breaking"] != [
                "score_descending", "popularity_descending", "book_id_ascending",
            ]
            or not self.hybrid["exclude_seen_books"]
            or self.knn["user_based"]["method"] != "cosine"
            or self.knn["item_based"]["method"] != "centered"
            or self.content_config["profile_method"] != "positive"
            or self.cold["rating_weight_formula"] != "max(rating - 3, 0)"
            or not self.cold["exclude_selected_books"] or not self.cold["exclude_rated_books"]
            or self.cold["missing_model_strategy"] != "proportional_weight_redistribution"
            or not np.isclose(sum(self.hybrid["weights"].values()), 1)
            or self.hybrid["weights"].get("SVD", 0) != 0
        ):
            raise ValueError("La configuration scientifique ne correspond pas au moteur restauré.")
