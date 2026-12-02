from io import BytesIO
from pathlib import Path

import pytest
import requests
from PIL import Image

from services.covers import Covers, candidates, download, image_is_cover
from services.search import Search
from services.storage import Library


@pytest.fixture(scope="module")
def search(engine):
    return Search(engine.r.catalog)


def test_catalog_filters_and_sort(search):
    assert 7 in search.find(" THE  HOBBIT ")
    assert 7 in search.find("j.r.r. tolkien")
    assert 7 in search.find("978-0-618-26030-0")
    books = search.find("hobbit", genre="Fantasy", language="English", years=(1937, 1937), minimum=4)
    assert 7 in books
    assert search.find("hobbit", years=(2015, 2016)) != search.find("hobbit")
    assert not search.find("désolé profil non trouvé")
    by_rating = search.catalog.loc[search.find(sort="Note moyenne"), "average_rating"]
    assert by_rating.is_monotonic_decreasing


def test_library_isolation_persistence_and_history(tmp_path):
    library = Library(tmp_path)
    first, code = library.create()
    second, _ = library.create()
    library.toggle_favorite(first, 7)
    library.edit(first, 7, True, "À lire", 4)
    library.save_preferences(first, ["fantasy"], [7], {7: 5})
    library.save_name(first, "Meryem")
    assert library.restore("wrong") is None
    reopen = Library(tmp_path)
    assert reopen.restore(code) == first
    assert reopen.preferences(first) == ("Meryem", ["fantasy"], [7])
    assert reopen.entries(first)[7]["rating"] == 5
    assert reopen.entries(second) == {}
    assert reopen.history(second) == []
    reopen.toggle_favorite(first, 7)
    assert not reopen.entries(first)[7]["favorite"]
    reopen.remove(first, 7)
    assert reopen.entries(first) == {}
    assert reopen.history(first)[0]["action"] == "Retiré de la bibliothèque"
    with pytest.raises(ValueError):
        library.edit(first, 7, True, "Lu", 8)
    assert library.entries(first) == {}


def image_bytes(size=(120, 175), empty=False):
    image = Image.new("RGB", size, "white")
    if not empty:
        image.paste("black", (1, 5, 49, 59))
    result = BytesIO()
    image.save(result, "JPEG")
    return result.getvalue()


def test_rejects_invalid_generic_and_unsafe_images(engine):
    assert image_is_cover(image_bytes())
    assert not image_is_cover(image_bytes(size=(1, 1), empty=True))
    assert not image_is_cover(image_bytes(empty=True))
    assert not image_is_cover(b"invalid")
    assert download("http://127.0.0.1") is None
    assert list(candidates(engine.r.catalog.loc[1129], alternatives=False)) == []


def test_verified_candidates_cache_fallback_and_filtering(engine, tmp_path):
    seed = tmp_path / "missing.csv"
    fetched = []

    def fetch(url):
        fetched.append(url)
        if "openlibrary" in url:
            return image_bytes()
        return None

    covers = Covers(engine.r.catalog, tmp_path, seed=seed, fetch=fetch)
    covers.verify([1129], alternatives=True, cache_images=True)
    assert covers.rows[1129]["cover_source"] == "Open Library"
    assert len(fetched) == 1
    covers.verify([1129], alternatives=True, cache_images=True)
    assert len(fetched) == 1
    reload = Covers(engine.r.catalog, tmp_path, seed=seed)
    assert isinstance(reload.get(1129), Path)
    assert covers.display([8, 17, 1129, 7], 1, verify_budget=0) == [1129]


def test_network_failure_status(engine, tmp_path):
    def fetch(_url):
        raise requests.Timeout()

    covers = Covers(engine.r.catalog, tmp_path, seed=tmp_path / "missing.csv", fetch=fetch)
    covers.verify([7], alternatives=True)
    assert covers.rows[7]["verification_status"] == "unverified"
    assert covers.get(7) is None
