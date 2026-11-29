"""Registre des couvertures et vérification à la demande, sans exploration massive."""

import csv
import io
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

import requests
from PIL import Image, UnidentifiedImageError

from engine.loader import APP
from services.search import isbn13
from services.storage import DATA

FIELDS = ("book_id", "isbn", "cover_url", "cover_source", "verification_status", "verification_date")
SEED = APP / "assets" / "covers" / "cover_registry.csv"
GOODREADS = re.compile(r"^https://images\.gr-assets\.com/books/(\d+)[mls]/(\d+)\.jpg$")
OPENLIBRARY = re.compile(r"^https://covers\.openlibrary\.org/b/isbn/\d{13}-M\.jpg\?default=false$")
ALLOWED_HOSTS = {"images.gr-assets.com", "i.gr-assets.com", "covers.openlibrary.org"}
MAX_BYTES = 2_000_000
OPEN_LIBRARY_INTERVAL = 3.2


def candidates(book, alternatives=True):
    original = str(book["image_url"])
    if match := GOODREADS.fullmatch(original):
        stamp, edition = match.groups()
        if int(edition) == book["goodreads_book_id"]:
            yield (
                f"https://i.gr-assets.com/images/S/compressed.photo.goodreads.com/books/{stamp}l/{edition}.jpg",
                "Goodreads",
            )
            yield original, "Goodreads"
    isbn = isbn13(book)
    if alternatives and isbn:
        yield f"https://covers.openlibrary.org/b/isbn/{isbn}-M.jpg?default=false", "Open Library"


def download(url, get=requests.get):
    for _ in range(3):
        dest = urlsplit(url)
        if dest.scheme != "https" or dest.netloc not in ALLOWED_HOSTS:
            return None
        with get(url, timeout=(2, 4), stream=True, allow_redirects=False,
                 headers={"User-Agent": "BookWise/1.0 (university book discovery demo)"}) as response:
            if response.is_redirect:
                url = response.headers.get("location", "")
                continue
            if response.status_code in {404, 410}:
                return None
            response.raise_for_status()
            if not response.headers.get("content-type", "").lower().startswith("image/"):
                return None
            data = bytearray()
            for chunk in response.iter_content(16384):
                data.extend(chunk)
                if len(data) > MAX_BYTES:
                    return None
            return bytes(data) if image_is_cover(data) else None
    return None


def image_is_cover(data):
    try:
        with Image.open(io.BytesIO(data)) as image:
            width, height = image.size
            if not (65 <= width <= 2400 and 90 <= height <= 3200 and 0.35 <= width / height <= 1.12):
                return False
            image.load()
            return any(low != high for low, high in image.convert("RGB").resize((16, 16)).getextrema())
    except (ValueError, OSError, UnidentifiedImageError, Image.DecompressionBombError):
        return False


class Covers:
    def __init__(self, catalog, directory=DATA, seed=SEED, fetch=download):
        self.catalog, self.fetch = catalog, fetch
        self.directory = directory / "covers"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.directory / "cover_registry.csv"
        self.lock = Lock()
        self.probe_lock = Lock()
        self.provider_lock = Lock()
        self.last_open_library = -OPEN_LIBRARY_INTERVAL
        self.rows = {}
        for path in (seed, self.cache_file):
            if path.exists():
                with path.open(encoding="utf-8", newline="") as handle:
                    self.rows.update({int(row["book_id"]): row for row in csv.DictReader(handle)})

    def get(self, book):
        row = self.rows.get(int(book), {})
        if row.get("verification_status") != "verified":
            return None
        local = self.directory / f"{int(book)}.jpg"
        return local if local.is_file() else row["cover_url"]

    def _persist(self):
        temporary = self.cache_file.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(self.rows[key] for key in sorted(self.rows))
        temporary.replace(self.cache_file)

    def _verify(self, book_id, alternatives, cache_images):
        book = self.catalog.loc[book_id]
        result = dict(book_id=book_id, isbn=isbn13(book), cover_url="", cover_source="",
                      verification_status="unverified", verification_date=date.today().isoformat())
        network_error = False
        for url, source in candidates(book, alternatives):
            try:
                if source == "Open Library":
                    with self.provider_lock:
                        time.sleep(max(0, OPEN_LIBRARY_INTERVAL - (time.monotonic() - self.last_open_library)))
                        self.last_open_library = time.monotonic()
                        data = self.fetch(url)
                else:
                    data = self.fetch(url)
            except requests.RequestException:
                network_error = True
                continue
            if data:
                result.update(cover_url=url, cover_source=source, verification_status="verified")
                if cache_images:
                    with Image.open(io.BytesIO(data)) as image:
                        path = self.directory / f"{book_id}.jpg"
                        image.convert("RGB").save(path.with_suffix(".tmp"), format="JPEG", quality=88)
                        path.with_suffix(".tmp").replace(path)
                return result
        if alternatives and not network_error:
            result["verification_status"] = "invalid"
        return result

    def verify(self, ids, limit=12, alternatives=False, cache_images=False, force=False):
        with self.probe_lock:
            selected = []
            today = date.today()
            for book in dict.fromkeys(map(int, ids)):
                row = self.rows.get(book)
                usable = self.get(book)
                failed_same_day = row and (
                    row["verification_status"] == "invalid"
                    and date.fromisoformat(row["verification_date"]) >= today - timedelta(days=7)
                    or row["verification_status"] == "unverified" and not alternatives
                    and row["verification_date"] == today.isoformat()
                )
                if not force and (failed_same_day or (usable is not None and (
                    not cache_images or isinstance(usable, Path)
                ))):
                    continue
                if book in self.catalog.index:
                    selected.append(book)
                if len(selected) >= limit:
                    break
            if not selected:
                return
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(lambda book: self._verify(book, alternatives, cache_images), selected))
            with self.lock:
                for row in results:
                    prior = self.rows.get(row["book_id"], {})
                    if prior.get("verification_status") == "verified" and row["verification_status"] == "unverified":
                        continue
                    self.rows[row["book_id"]] = row
                self._persist()

    def display(self, ranking, limit, verify_budget=8):
        ordered = [int(book) for book in ranking]
        if not ordered or limit <= 0:
            return []
        front = []
        count = 0
        for book in ordered:
            front.append(book)
            count += self.get(book) is not None
            if count >= limit:
                break
        if verify_budget:
            self.verify(front, limit=verify_budget)
        result = []
        for book in ordered:
            if self.get(book) is not None:
                result.append(book)
                if len(result) == limit:
                    break
        return result
