from functools import lru_cache

import streamlit as st

from components.reader import Reader
from components.science import about, laboratory, performance
from components.ui import BRAND, navigation, style
from engine.loader import Resources
from engine.recommend import Engine
from services.covers import Covers
from services.search import Search
from services.storage import Library

st.set_page_config(page_title="BookWise", page_icon=str(BRAND / "favicon.png"), layout="wide")
st.html(style())


@st.cache_resource(show_spinner=False)
def load_app():
    engine = Engine(Resources())
    search = Search(engine.r.catalog)
    return engine, search, Covers(engine.r.catalog), Library()


def main():
    try:
        with st.spinner("Ouverture du catalogue…"):
            engine, search, covers, library = load_app()
    except (KeyError, ValueError, OSError):
        st.error("Les ressources locales de BookWise sont indisponibles. Vérifiez le clonage et lancez le script de vérification.")
        st.stop()
    if "profile_id" not in st.session_state:
        st.session_state.profile_id, st.session_state.profile_code = library.create()
    if "rank_cache" not in st.session_state:
        st.session_state.rank_cache = lru_cache(maxsize=1)(
            lambda selected, ratings, genres: engine.cold_start(selected, dict(ratings), genres)
        )
    for key in ("cat_query", "cat_genre", "cat_language", "cat_year", "cat_min", "cat_sort"):
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]
    st.session_state.setdefault("page", "Accueil")
    st.session_state.rendered_page = st.session_state.page

    reader = Reader(engine, search, covers, library, st.session_state.profile_id)
    navigation(reader.name)
    routes = {
        "Accueil": reader.home,
        "Explorer": reader.explore,
        "Pour vous": reader.recommendations,
        "Mes préférences": reader.preferences_page,
        "Détails": reader.detail,
        "Ma bibliothèque": reader.library_page,
        "Profil": reader.profile_page,
        "Laboratoire": lambda: laboratory(engine),
        "Performances": lambda: performance(engine),
        "À propos": lambda: about(engine),
    }
    routes[st.session_state.page]()
    st.html('<footer class="bw-footer">BookWise · Goodbooks-10k</footer>')


main()
