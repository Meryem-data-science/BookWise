"""Inférence des phases 9 et 10 de BookWise.ipynb avec les artefacts d'origine."""

from dataclasses import dataclass
from functools import cached_property

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.preprocessing import normalize


def minmax(values):
    values = np.asarray(values, dtype=np.float64)
    if not values.size:
        return values
    if not np.isfinite(values).all():
        raise ValueError("Scores invalides.")
    amplitude = values.max() - values.min()
    return (values - values.min()) / amplitude if amplitude else np.zeros_like(values)


@dataclass(frozen=True)
class Ranking:
    strategy: str
    ids: np.ndarray
    scores: np.ndarray
    components: dict
    weights: dict

    def visible(self, limit, eligible=None):
        """Applique les contraintes visuelles après le classement intégral."""
        books = self.ids if eligible is None else [b for b in self.ids if b in eligible]
        return [int(book) for book in books[:limit]]

    def explanation(self, book):
        pos = np.flatnonzero(self.ids == book)
        if not len(pos):
            return {}
        return {name: float(values[pos[0]]) for name, values in self.components.items()}


class Engine:
    def __init__(self, resources):
        self.r = resources

    @cached_property
    def content_transpose(self):
        return self.r.content.T.tocsr()

    @cached_property
    def collaborative_matrices(self):
        train = self.r.train
        binary = train.copy()
        binary.data[:] = 1
        centered = train.copy()
        centered.data -= np.repeat(self.r.means, np.diff(train.indptr)).astype(np.float32)
        centered.eliminate_zeros()
        normalized = normalize(train, norm="l2", axis=1).tocsr()
        return binary, binary.T.tocsr(), centered, normalized, normalized.T.tocsr()

    def _rank(self, strategy, candidates, scores, components=None, weights=None):
        order = np.lexsort((
            self.r.books[candidates], -self.r.counts[candidates], -scores,
        ))
        return Ranking(
            strategy, self.r.books[candidates[order]], np.asarray(scores)[order],
            {name: values[order] for name, values in (components or {}).items()},
            weights or {},
        )

    def _content(self, indices, weights):
        if not len(indices):
            return None
        weights = np.asarray(weights, dtype=np.float32)
        profile = csr_matrix(weights.reshape(1, -1)) @ self.r.content[indices]
        profile = normalize(profile, norm="l2").tocsr()
        return np.clip((profile @ self.content_transpose).toarray().ravel(), 0, 1)

    def cold_start(self, selected_books=(), ratings=None, selected_genres=()):
        ratings = {int(book): float(value) for book, value in (ratings or {}).items()}
        preferences = dict.fromkeys(map(int, selected_books), self.r.cold["selected_book_weight"])
        for book, rating in ratings.items():
            if not np.isfinite(rating) or not 1 <= rating <= 5:
                raise ValueError("La note doit être comprise entre 1 et 5.")
            preferences[book] = max(rating - 3, 0)
        if preferences.keys() - self.r.book_index.keys():
            raise ValueError("Identifiant de livre inconnu.")
        genres = {str(g).strip().lower() for g in selected_genres}
        if genres - set(self.r.cold["available_genres"]):
            raise ValueError("Genre inconnu.")

        mask = np.ones(len(self.r.books), dtype=bool)
        mask[[self.r.book_index[book] for book in preferences]] = False
        candidates = np.flatnonzero(mask)
        positive = [(self.r.book_index[book], weight) for book, weight in preferences.items() if weight > 0]
        indices, weights = zip(*positive) if positive else ((), ())
        content = self._content(list(indices), weights)
        genre = np.array([len(row & genres) / len(genres) for row in self.r.genres]) if genres else None
        if content is not None and genre is not None:
            parts = {"Contenu": minmax(content[candidates]), "Genres": minmax(genre[candidates])}
            config = self.r.cold["combined_preferences"]
            weights = {"Contenu": config["content_weight"], "Genres": config["genre_weight"]}
            scores = sum(weights[name] * part for name, part in parts.items())
            return self._rank("Contenu et genres", candidates, scores, parts, weights)
        if content is not None:
            return self._rank("Similarité de contenu", candidates, content[candidates], {"Contenu": content[candidates]})
        if genre is not None:
            return self._rank("Genres préférés", candidates, genre[candidates], {"Genres": genre[candidates]})
        return self._rank("Popularité", candidates, self.r.counts[candidates].astype(np.float64))

    def _user_scores(self, user):
        binary, binary_t, centered, normalized, normalized_t = self.collaborative_matrices
        config = self.r.knn["user_based"]
        similarities = np.clip((normalized[user] @ normalized_t).toarray().ravel(), -1, 1)
        common = (binary[user] @ binary_t).toarray().ravel()
        valid = (common >= config["min_support"]) & (similarities > 0)
        valid[user] = False
        indices = np.flatnonzero(valid)
        order = np.lexsort((self.r.users[indices], -similarities[indices]))
        neighbors = indices[order[:config["n_neighbors"]]]
        weights = similarities[neighbors]
        return self._regularized(
            self.r.means[user], centered[neighbors].T.dot(weights),
            binary[neighbors].T.dot(weights), np.asarray(binary[neighbors].sum(axis=0)).ravel(),
            config["alpha"],
        )

    @staticmethod
    def _regularized(mean, numerator, denominator, votes, alpha):
        predictions = np.full(len(votes), mean)
        valid = denominator > 0
        predictions[valid] += numerator[valid] / denominator[valid]
        return np.clip(mean + votes / (votes + alpha) * (predictions - mean), 1, 5)

    def _item_scores(self, user, history):
        mean = self.r.means[user]
        weights = self.r.graph[:, history.indices]
        return self._regularized(
            mean, weights.dot(history.data - mean), np.asarray(weights.sum(axis=1)).ravel(),
            weights.getnnz(axis=1), self.r.knn["item_based"]["alpha"],
        )

    def historical(self, user_id, method="Hybride", factor_scores=None):
        user = self.r.user_index[user_id]
        history = self.r.train.getrow(user)
        available = np.ones(len(self.r.books), dtype=bool)
        available[history.indices] = False
        candidates = np.flatnonzero(available)
        if factor_scores is not None:
            return self._rank(method, candidates, factor_scores[candidates])

        positive = history.data >= self.r.content_config["min_positive_rating"]
        models = {
            "User": lambda: self._user_scores(user),
            "Content": lambda: self._content(history.indices[positive], history.data[positive] - 3),
            "Item": lambda: self._item_scores(user, history),
            "Popularity": lambda: self.r.counts.astype(np.float64),
        }
        if method != "Hybride":
            scores = models[method]()
            if scores is None:
                method, scores = "Popularity", models["Popularity"]()
            return self._rank(method, candidates, scores[candidates])
        parts = {}
        weights = {}
        for name, weight in self.r.hybrid["weights"].items():
            if weight > 0:
                raw = models[name]()
                if raw is not None:
                    parts[name] = minmax(raw[candidates])
                    weights[name] = weight
        total = sum(weights.values())
        weights = {name: weight / total for name, weight in weights.items()}
        scores = sum(weights[name] * part for name, part in parts.items())
        return self._rank(method, candidates, scores, parts, weights)

    def similar(self, book):
        index = self.r.book_index[book]
        candidates = np.delete(np.arange(len(self.r.books)), index)
        scores = self._content([index], [1])
        return self._rank("Similarité de contenu", candidates, scores[candidates])
