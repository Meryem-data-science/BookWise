import hashlib
import json
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from engine.loader import APP

DATA = Path(os.environ.get("BOOKWISE_DATA_DIR", APP / ".local"))
STATES = ("À lire", "En cours", "Lu")
SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
  id TEXT PRIMARY KEY, name TEXT NOT NULL DEFAULT '',
  genres TEXT NOT NULL DEFAULT '[]', selected TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS books (
  profile TEXT NOT NULL REFERENCES profiles(id), book INTEGER NOT NULL,
  favorite INTEGER NOT NULL DEFAULT 0, status TEXT, rating INTEGER CHECK(rating BETWEEN 1 AND 5),
  PRIMARY KEY(profile, book)
);
CREATE TABLE IF NOT EXISTS history (
  id INTEGER PRIMARY KEY, profile TEXT NOT NULL REFERENCES profiles(id),
  book INTEGER NOT NULL, action TEXT NOT NULL, date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


class Library:
    def __init__(self, directory=DATA):
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "profiles.sqlite3"
        with self.connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def identify(code):
        return hashlib.sha256(code.encode()).hexdigest()

    def create(self):
        code = secrets.token_urlsafe(24)
        profile = self.identify(code)
        with self.connect() as db:
            db.execute("INSERT INTO profiles(id) VALUES (?)", (profile,))
        return profile, code

    def restore(self, code):
        if not re.fullmatch(r"[A-Za-z0-9_-]{32}", code):
            return None
        profile = self.identify(code)
        with self.connect() as db:
            return profile if db.execute("SELECT 1 FROM profiles WHERE id=?", (profile,)).fetchone() else None

    def preferences(self, profile):
        with self.connect() as db:
            row = db.execute("SELECT name, genres, selected FROM profiles WHERE id=?", (profile,)).fetchone()
        return row["name"], json.loads(row["genres"]), json.loads(row["selected"])

    def save_name(self, profile, name):
        with self.connect() as db:
            db.execute("UPDATE profiles SET name=? WHERE id=?", (name.strip()[:40], profile))

    def save_preferences(self, profile, genres, selected, ratings):
        with self.connect() as db:
            db.execute("UPDATE profiles SET genres=?,selected=? WHERE id=?",
                       (json.dumps(sorted(set(genres))), json.dumps(list(dict.fromkeys(selected))), profile))
            for book, rating in ratings.items():
                self._update(db, profile, int(book), "rating", rating)

    def entries(self, profile):
        with self.connect() as db:
            rows = db.execute(
                "SELECT book, favorite, status, rating FROM books WHERE profile=? ORDER BY book",
                (profile,),
            ).fetchall()
        return {row["book"]: dict(row) for row in rows}

    def history(self, profile):
        with self.connect() as db:
            rows = db.execute(
                "SELECT book, action, date FROM history WHERE profile=? ORDER BY id DESC LIMIT 100", (profile,),
            ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def _update(db, profile, book, field, value):
        labels = {
            "favorite": "Favori ajouté" if value else "Favori retiré",
            "status": f"Statut · {value}" if value else "Statut effacé",
            "rating": f"Note · {value}/5" if value else "Note effacée",
        }
        if field not in labels or not isinstance(book, int) or book < 1:
            raise ValueError("Modification invalide.")
        if field == "status" and value is not None and value not in STATES:
            raise ValueError("Statut invalide.")
        if field == "rating" and value is not None and (type(value) is not int or not 1 <= value <= 5):
            raise ValueError("Note invalide.")
        if field == "favorite" and type(value) is not bool:
            raise ValueError("Favori invalide.")
        cursor = db.execute(
            f"INSERT INTO books(profile, book, {field}) SELECT ?, ?, ? "
            "WHERE ? OR EXISTS (SELECT 1 FROM books WHERE profile=? AND book=?) "
            f"ON CONFLICT(profile, book) DO UPDATE SET {field}=excluded.{field} "
            f"WHERE books.{field} IS NOT excluded.{field}",
            (profile, book, value, bool(value), profile, book),
        )
        db.execute(
            "DELETE FROM books WHERE profile=? AND book=? AND favorite=0 AND status IS NULL AND rating IS NULL",
            (profile, book),
        )
        if cursor.rowcount:
            db.execute("INSERT INTO history(profile, book, action) VALUES (?, ?, ?)", (profile, book, labels[field]))

    def update(self, profile, book, field, value):
        with self.connect() as db:
            self._update(db, profile, book, field, value)

    def edit(self, profile, book, favorite, status, rating):
        with self.connect() as db:
            for field, value in (("favorite", favorite), ("status", status), ("rating", rating)):
                self._update(db, profile, book, field, value)

    def toggle_favorite(self, profile, book):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT favorite FROM books WHERE profile=? AND book=?", (profile, book)).fetchone()
            self._update(db, profile, book, "favorite", not bool(row and row["favorite"]))

    def remove(self, profile, book):
        with self.connect() as db:
            deleted = db.execute("DELETE FROM books WHERE profile=? AND book=?", (profile, book))
            if deleted.rowcount:
                db.execute("INSERT INTO history(profile, book, action) VALUES (?, ?, ?)",
                           (profile, book, "Retiré de la bibliothèque"))
