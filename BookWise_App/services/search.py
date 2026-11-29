import unicodedata

import pandas as pd


GENRES = {
    "adventure": "Aventure", "biography": "Biographie", "children": "Jeunesse",
    "classics": "Classiques", "comedy": "Comédie", "contemporary": "Contemporain",
    "crime": "Policier", "drama": "Drame", "dystopia": "Dystopie", "fantasy": "Fantasy",
    "fiction": "Fiction", "historical fiction": "Roman historique", "history": "Histoire",
    "horror": "Horreur", "mystery": "Mystère", "non-fiction": "Non-fiction",
    "philosophy": "Philosophie", "poetry": "Poésie", "psychology": "Psychologie",
    "romance": "Romance", "science-fiction": "Science-fiction", "thriller": "Thriller",
    "young adult": "Young Adult",
}


def normalize(value):
    return "".join(
        char for char in unicodedata.normalize("NFKD", str(value).casefold())
        if not unicodedata.combining(char)
    ).strip()


def genre_name(genre):
    return GENRES.get(normalize(genre), str(genre))


def display_genres(values):
    specific = [genre_name(g) for g in values if normalize(g) != "fiction"]
    return specific or [genre_name(g) for g in values]


def isbn13(book):
    value = book["isbn13_final"]
    return str(value) if pd.notna(value) and str(value).isdigit() and len(str(value)) == 13 else ""


class Search:
    def __init__(self, catalog):
        self.catalog = catalog
        fields = ["title", "authors", "isbn", "isbn10_corrected", "isbn13", "isbn13_final"]
        self.index = catalog[fields].fillna("").agg(" ".join, axis=1).map(normalize)
        self.genres = {
            normalize(genre): frozenset(catalog.index[catalog["genres"].map(lambda row: genre in row)])
            for genre in sorted({genre for row in catalog["genres"] for genre in row})
        }

    def find(self, query="", genre=None, language=None, years=None, minimum=0,
             sort="Popularité", within=None):
        books = self.catalog if within is None else self.catalog.loc[list(within)]
        for term in normalize(query).split():
            term = term.replace("-", "") if term.replace("-", "").isdigit() else term
            books = books[self.index.loc[books.index].str.contains(term, regex=False)]
        if genre:
            books = books[books.index.isin(self.genres.get(normalize(genre), ()))]
        if language:
            books = books[books["language"] == language]
        if years is not None:
            books = books[books["original_publication_year"].between(*years)]
        if minimum:
            books = books[books["average_rating"] >= minimum]
        col = {"Popularité": "ratings_count", "Note moyenne": "average_rating", "Titre": "title"}[sort]
        return books.sort_values(
            [col, "book_id"], ascending=[sort == "Titre", True],
            key=lambda series: series.map(normalize) if series.name == "title" else series,
        ).index.tolist()
