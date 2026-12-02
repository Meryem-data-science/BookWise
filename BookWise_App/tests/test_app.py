from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from services.covers import Covers


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(Covers, "verify", lambda *args, **kwargs: None)
    at = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py", default_timeout=15).run()
    assert not at.exception
    return at


def click(at, label):
    widget = next(button for button in at.button if button.label == label)
    widget.click().run()
    assert not at.exception
    return at


def test_navigation_and_charts(app):
    for name in ["Explorer", "Pour vous", "Mes préférences", "Ma bibliothèque",
                 "Laboratoire", "Performances", "À propos", "Mon profil"]:
        click(app, name)
        if name == "Performances":
            assert len(app.get("plotly_chart")) == 6


def test_catalog_search_pagination_detail_and_library(app):
    app.text_input(key="global_query").set_value("1984")
    click(app, "Rechercher")
    assert app.text_input(key="cat_query").value == "1984"
    app.button(key="detail_catalog_13").click().run()
    assert not app.exception
    next(item for item in app.checkbox if item.label == "Favori").check()
    next(item for item in app.selectbox if item.label == "Statut de lecture").select("À lire")
    next(item for item in app.get("segmented_control") if item.label == "Note sur 5").set_value(4)
    click(app, "Enregistrer")
    assert any(b.label == "Retirer de la bibliothèque" for b in app.button)
    click(app, "Ma bibliothèque")
    assert any(b.key == "detail_library_13" for b in app.button)
    app.button(key="detail_library_13").click().run()
    click(app, "Retirer de la bibliothèque")
    click(app, "Ma bibliothèque")
    assert any("Aucun livre" in item.value for item in app.info)
    click(app, "Explorer")
    click(app, "Réinitialiser")
    assert app.text_input(key="cat_query").value == ""
    app.button(key="cat_page_next").click().run()
    assert any("Page 2 /" in item.value for item in app.caption)


def test_personalization_and_top_k(app):
    click(app, "Mes préférences")
    click(app, "Commencer")
    app.get("pills")[0].set_value(["fantasy"]).run()
    click(app, "Continuer")
    for book in (1, 2, 3, 4, 5):
        app.button(key=f"choose_{book}").click().run()
    click(app, "Continuer")
    app.get("segmented_control")[0].set_value(5).run()
    click(app, "Voir mes recommandations")
    assert any("Contenu et genres" in cap.value for cap in app.caption)
    for limit in [5, 10, 20]:
        next(box for box in app.selectbox if box.label == "Nombre de livres").select(limit).run()
        cards = [b for b in app.button if (b.key or "").startswith("detail_recs_")]
        assert len(cards) == limit
        assert not {int(card.key.rsplit("_", 1)[1]) for card in cards} & {1, 2, 3, 4, 5}
    save = next(b for b in app.button if (b.key or "").startswith("save_recs_"))
    save.click().run()
    click(app, "Ma bibliothèque")
    assert len([b for b in app.button if (b.key or "").startswith("detail_library_")]) == 2


def test_profile_switch_and_restore(app):
    click(app, "Mon profil")
    current = app.session_state["profile_code"]
    next(item for item in app.text_input if item.label == "Prénom ou pseudonyme").set_value("Camille")
    click(app, "Enregistrer")
    click(app, "Ouvrir un nouveau profil")
    assert app.session_state["profile_code"] != current
    next(item for item in app.text_input if item.label == "Votre code de récupération").set_value(current)
    click(app, "Restaurer le profil")
    assert app.session_state["profile_code"] == current
    assert any(button.label == "Profil · Camille" for button in app.button)
