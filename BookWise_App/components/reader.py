from html import escape
from math import ceil

import pandas as pd
import streamlit as st

from components.ui import book_markup, cards, cover_markup, go, heading, progress, section, stars
from services.search import GENRES, genre_name, isbn13, normalize
from services.storage import STATES

PAGE_SIZE = 12
SORTS = ("Popularité", "Note moyenne", "Titre")


def reset_page(key):
    st.session_state[key] = 1


def paginate(label, ids, size=PAGE_SIZE):
    key = f"{label}_page"
    total = max(1, ceil(len(ids) / size))
    page = max(1, min(st.session_state.get(key, 1), total))
    before, value, after = st.columns([1, 2, 1], gap="small")
    before.button("Précédent", key=f"{key}_prev", icon=":material/arrow_back:", disabled=page == 1,
                  on_click=st.session_state.update, args=({key: page - 1},), width="stretch")
    value.caption(f"Page {page} / {total}")
    after.button("Suivant", key=f"{key}_next", icon=":material/arrow_forward:", disabled=page >= total,
                 on_click=st.session_state.update, args=({key: page + 1},), width="stretch")
    return ids[(page - 1) * size:page * size]


class Reader:
    def __init__(self, engine, search, covers, library, profile):
        self.engine, self.search, self.covers, self.library = engine, search, covers, library
        self.catalog = engine.r.catalog
        self.profile = profile
        self.name, self.genres, self.selected = library.preferences(profile)
        self.entries = library.entries(profile)
        self.ratings = {book: item["rating"] for book, item in self.entries.items() if item["rating"] is not None}

    def cards(self, books, key, columns=4, reading_action=False):
        cards(books, self.catalog, self.covers, self.library, self.profile, key, columns, reading_action)

    def ranking(self):
        return st.session_state.rank_cache(
            tuple(self.selected), tuple(self.ratings.items()), tuple(self.genres),
        )

    def home(self):
        with st.container(key="bw_hero"):
            if self.name:
                title = f'Bienvenue, <span class="bw-accent">{escape(self.name)} !</span>'
            else:
                title = 'Votre prochaine <span class="bw-accent">lecture</span> commence ici.'
            st.html(f'<h1 class="bw-hero-title">{title}</h1>'
                    '<p class="bw-sub">Des livres à découvrir, au rythme de vos goûts.</p>')
            first, second, _ = st.columns([1.15, 1, 1])
            first.button("Mes recommandations", type="primary", icon=":material/auto_awesome:", on_click=go,
                         args=("Pour vous",), width="stretch")
            second.button("Explorer le catalogue", icon=":material/explore:", on_click=go,
                          args=("Explorer",), width="stretch")
        shelf, rail = st.columns([3.65, 1.2], gap="medium")
        with shelf:
            ranking = self.ranking()
            section("Vos recommandations" if ranking.strategy != "Popularité" else "Les plus lus", sparkle=True)
            self.cards(self.covers.display(ranking.ids, 4, verify_budget=0), "home")
        with rail:
            with st.container(border=True):
                section("Mes favoris")
                self.rail_list([book for book, item in self.entries.items() if item["favorite"]],
                               "Enregistrez vos coups de cœur.", "favorites")
            with st.container(border=True):
                section("À lire plus tard")
                self.rail_list([book for book, item in self.entries.items() if item["status"] == "À lire"],
                               "Retrouvez votre liste de lecture ici.", "later")
        section("Explorer par genre")
        genres = ("fantasy", "romance", "science-fiction", "thriller", "classics")
        for column, genre in zip(st.columns(len(genres), gap="small"), genres):
            column.button(genre_name(genre), key=f"home_genre_{genre}", width="stretch",
                          on_click=self.open_genre, args=(genre,))
        with st.expander("Comment fonctionne BookWise ?"):
            st.write("Choisissez des genres et des livres, puis retrouvez des recommandations calculées à partir de vos goûts.")
            st.button("Personnaliser", on_click=self.start_preferences, args=(True,))

    def rail_list(self, books, empty, key):
        if not books:
            st.caption(empty)
        for book in books[:3]:
            row = self.catalog.loc[book]
            st.html(f'<div class="bw-rail-item">{escape(row["title"])}<small>{escape(row["authors"])}</small></div>')
        st.button("Voir la bibliothèque", key=f"rail_{key}", icon=":material/arrow_forward:",
                  on_click=go, args=("Ma bibliothèque",))

    @staticmethod
    def open_genre(genre):
        st.session_state.update(cat_genre=genre, cat_query="", cat_page=1)
        go("Explorer")

    @staticmethod
    def clear_catalog():
        for key in ("cat_query", "cat_genre", "cat_language", "cat_year", "cat_min", "cat_sort"):
            st.session_state.pop(key, None)
        reset_page("cat_page")

    def explore(self):
        heading("Explorer", accent="le catalogue")
        changes = dict(on_change=reset_page, args=("cat_page",))
        query = st.text_input("Livre, auteur ou ISBN", key="cat_query", icon=":material/search:", **changes)
        first, second, third = st.columns(3)
        genre = first.selectbox("Genre", [None, *GENRES], format_func=lambda g: genre_name(g) if g else "Tous",
                                key="cat_genre", **changes)
        languages = sorted(self.catalog["language"].dropna().unique(), key=normalize)
        language = second.selectbox("Langue", [None, *languages], format_func=lambda v: v or "Toutes",
                                    key="cat_language", **changes)
        sort = third.selectbox("Trier par", SORTS, key="cat_sort", **changes)
        with st.expander("Plus de filtres"):
            first, second = st.columns([2, 1])
            dates = self.catalog["original_publication_year"].dropna()
            bounds = int(dates.min()), int(dates.max())
            years = first.slider("Année de publication", *bounds, value=bounds, key="cat_year", **changes)
            minimum = second.slider("Note minimale", 0.0, 5.0, value=0.0, step=.5, key="cat_min", **changes)
        st.button("Réinitialiser", key="cat_reset", on_click=self.clear_catalog, icon=":material/restart_alt:")
        results = self.search.find(query, genre, language, None if years == bounds else years, minimum, sort)
        if not results:
            st.info("Aucun livre trouvé.")
            return
        st.caption(f"{len(results):,} livres".replace(",", " "))
        books = paginate("cat", results)
        self.covers.verify(books, limit=6)
        self.cards(books, "catalog")

    def start_preferences(self, reset=False):
        if reset or "wizard" not in st.session_state:
            st.session_state.wizard = {
                "step": 1, "genres": list(self.genres), "books": list(self.selected),
                "ratings": dict(self.ratings), "changed_ratings": set(),
            }
            for key in ("wizard_genres", "wizard_query", "wizard_genre", "wizard_page"):
                st.session_state.pop(key, None)
        go("Mes préférences")

    @staticmethod
    def step(number):
        st.session_state.wizard["step"] = number
        if number == 3:
            reset_page("wizard_page")

    @staticmethod
    def toggle_selected(book):
        order = st.session_state.wizard["books"]
        if book in order:
            order.remove(book)
        else:
            order.append(book)

    @staticmethod
    def wizard_note(book):
        draft = st.session_state.wizard
        draft["ratings"][book] = st.session_state[f"wizard_note_{book}"]
        draft["changed_ratings"].add(book)

    def save_wizard(self):
        draft = st.session_state.wizard
        self.library.save_preferences(
            self.profile, draft["genres"], draft["books"],
            {book: draft["ratings"][book] for book in draft["books"] if book in draft["changed_ratings"]},
        )
        self.step(5)
        go("Pour vous")

    def preferences_page(self):
        if "wizard" not in st.session_state:
            self.start_preferences()
        draft = st.session_state.wizard
        step = draft["step"]
        if step == 5:
            step = draft["step"] = 2
        progress(step)
        if step == 1:
            with st.container(key="bw_hero"):
                heading("Affinez", "Quelques choix suffisent pour créer votre sélection.", "vos recommandations")
                st.button("Commencer", type="primary", icon=":material/arrow_forward:", on_click=self.step, args=(2,))
        elif step == 2:
            heading("Quels genres", "Choisissez vos genres préférés.", "vous plaisent ?")
            draft["genres"] = st.pills("Genres", list(GENRES), selection_mode="multi",
                                      format_func=genre_name, default=draft["genres"],
                                      key="wizard_genres", label_visibility="collapsed")
        elif step == 3:
            heading("Sélectionnez", "Cinq livres ou plus aident à affiner votre sélection.", "vos livres préférés")
            first, second = st.columns([3, 1])
            changes = dict(on_change=reset_page, args=("wizard_page",))
            query = first.text_input("Livre ou auteur", icon=":material/search:", key="wizard_query", **changes)
            genre = second.selectbox("Genre", [None, *GENRES], key="wizard_genre",
                                     format_func=lambda g: genre_name(g) if g else "Tous", **changes)
            results = self.search.find(query, genre)
            if results:
                books = paginate("wizard", results, size=10)
                self.covers.verify(books, limit=5)
                self.selection_cards(books, draft["books"])
            else:
                st.info("Aucun livre trouvé.")
            st.caption(f'{len(draft["books"])} livres sélectionnés')
            if draft["books"]:
                with st.expander("Livres sélectionnés"):
                    for book in draft["books"]:
                        st.button(f"Retirer · {self.catalog.loc[book, 'title']}", key=f"wizard_list_{book}",
                                  on_click=self.toggle_selected, args=(book,))
        elif step == 4:
            heading("Évaluez", "Choisissez une note de 1 à 5 pour les livres que vous souhaitez noter.", "vos livres")
            if not draft["books"]:
                st.info("Vous pouvez continuer avec les genres sélectionnés.")
            self.rating_cards(draft)
        if step > 1:
            left, _, right = st.columns([1.25, 2, 1.5], gap="small")
            left.button("Retour", icon=":material/arrow_back:", on_click=self.step, args=(step - 1,), width="stretch")
            if step < 4:
                right.button("Continuer", type="primary", icon=":material/arrow_forward:",
                             on_click=self.step, args=(step + 1,), width="stretch")
            else:
                right.button("Voir mes recommandations", type="primary", icon=":material/auto_awesome:",
                             on_click=self.save_wizard, width="stretch")

    def selection_cards(self, books, selected):
        with st.container(key="grid_selection"):
            for start in range(0, len(books), 5):
                for column, book in zip(st.columns(5, gap="small"), books[start:start + 5]):
                    with column, st.container(border=True, key=f"selectbook_{book}"):
                        st.html(book_markup(self.catalog.loc[book], self.covers.get(book)))
                        chosen = book in selected
                        st.button("Sélectionné" if chosen else "Sélectionner", key=f"choose_{book}", width="stretch",
                                  icon=":material/check:" if chosen else ":material/add:",
                                  type="primary" if chosen else "secondary", on_click=self.toggle_selected, args=(book,))

    def rating_cards(self, draft):
        with st.container(key="grid_notes"):
            for start in range(0, len(draft["books"]), 4):
                for column, book in zip(st.columns(4, gap="small"), draft["books"][start:start + 4]):
                    with column, st.container(border=True, key=f"book_wizard_{book}"):
                        st.html(book_markup(self.catalog.loc[book], self.covers.get(book)))
                        st.segmented_control(
                            "Note sur 5", [1, 2, 3, 4, 5], default=draft["ratings"].get(book),
                            format_func=lambda note: f"{note} ★", key=f"wizard_note_{book}",
                            on_change=self.wizard_note, args=(book,),
                        )

    def recommendations(self):
        wizard = st.session_state.get("wizard", {})
        if wizard.get("step") == 5:
            progress(5)
        with st.container(key="bw_hero"):
            heading("Vos", "Des livres choisis pour vous." if self.genres or self.ratings or self.selected
                    else "Découvrez les titres les plus lus ou personnalisez votre sélection.", "recommandations")
            st.button("Modifier mes préférences" if self.genres or self.ratings or self.selected else "Personnaliser",
                      on_click=self.start_preferences, args=(True,), icon=":material/tune:")
        with st.spinner("Calcul des recommandations…"):
            ranking = self.ranking()
        filter_col, top = st.columns([4, 1])
        prominent = ["fantasy", "science-fiction", "thriller", "romance", "classics"]
        with filter_col:
            chosen = st.pills("Filtrer les recommandations", ["Pour vous", *prominent, "Autres genres"],
                              default="Pour vous", format_func=genre_name, label_visibility="collapsed")
            if chosen == "Autres genres":
                chosen = st.selectbox("Genre", [g for g in GENRES if g not in prominent], format_func=genre_name)
        limit = top.selectbox("Nombre de livres", [5, 10, 20], index=1, format_func=lambda x: f"Top {x}")
        allowed = self.search.genres.get(normalize(chosen), ()) if chosen in GENRES else None
        ordered = ranking.ids if allowed is None else [book for book in ranking.ids if book in allowed]
        with st.spinner("Vérification des couvertures…"):
            books = self.covers.display(ordered, limit)
        st.caption(f"Stratégie · {ranking.strategy}")
        if books:
            self.cards(books, "recs", columns=5, reading_action=True)
            with st.expander("Pourquoi ces recommandations ?"):
                selected = st.selectbox("Livre", books, format_func=lambda b: self.catalog.loc[b, "title"],
                                        key="why_recommendation")
                self.explain(ranking, selected)
        else:
            st.info("Aucun livre avec une couverture vérifiée pour cette sélection.")
        if 0 < len(books) < limit:
            st.caption(f"{len(books)} couvertures vérifiées disponibles.")

    @staticmethod
    def explain(ranking, book):
        parts = ranking.explanation(book)
        sentences = []
        if parts.get("Contenu", 0) > 0:
            sentences.append("Son titre, ses auteurs, ses genres ou ses tags ressemblent à ceux de vos livres préférés.")
        if parts.get("Genres", 0) > 0:
            sentences.append("Le livre correspond à un ou plusieurs genres que vous avez choisis.")
        if ranking.strategy == "Popularité":
            sentences.append("Ce livre figure parmi les plus évalués dans les données d’entraînement.")
        if not sentences:
            sentences.append("La popularité départage les livres à score égal.")
        for sentence in sentences:
            st.write(sentence)

    def detail(self):
        book = st.session_state.detail_book
        if st.session_state.pop("detail_saved", False):
            st.toast("Bibliothèque mise à jour.", icon=":material/check:")
        row = self.catalog.loc[book]
        st.button("Retour", icon=":material/arrow_back:", on_click=go, args=(st.session_state.detail_origin,))
        self.covers.verify([book], limit=1, alternatives=True)
        picture, text = st.columns([1.1, 2.3], gap="large")
        with picture:
            st.html(cover_markup(self.covers.get(book), large=True))
        with text:
            heading(row["title"], row["authors"])
            info = [f'★ {row["average_rating"]:.2f}/5'.replace(".", ","), f'{int(row["ratings_count"]):,} avis'.replace(",", " ")]
            if pd.notna(row["original_publication_year"]):
                info.append(str(int(row["original_publication_year"])))
            if pd.notna(row["language"]):
                info.append(row["language"])
            st.write(" · ".join(info))
            tags = " ".join(f'<span class="bw-tag">{escape(genre_name(g))}</span>' for g in row["genres"])
            if tags:
                st.html(f'<div class="bw-book-meta">{tags}</div>')
            if isbn := isbn13(row):
                st.caption(f"ISBN · {isbn}")
            entry = self.entries.get(book, {})
            with st.form(f"edit_book_{self.profile}_{book}"):
                favorite = st.checkbox("Favori", value=bool(entry.get("favorite", False)))
                status_options = [None, *STATES]
                status = st.selectbox("Statut de lecture", status_options,
                                      index=status_options.index(entry.get("status")), format_func=lambda v: v or "Aucun")
                rating = stars(book, entry.get("rating"), f"detail_rating_{self.profile}")
                if st.form_submit_button("Enregistrer", type="primary", icon=":material/bookmark:"):
                    self.library.edit(self.profile, book, favorite, status, rating)
                    st.session_state.detail_saved = True
                    st.rerun()
            if entry:
                st.button("Retirer de la bibliothèque", key=f"remove_detail_{book}", on_click=self.remove_from_library,
                          args=(book,), icon=":material/delete:")
            if st.session_state.detail_origin in {"Pour vous", "Accueil"}:
                with st.expander("Pourquoi ce livre ?"):
                    recommendation = self.ranking()
                    if book in recommendation.ids:
                        self.explain(recommendation, book)
                    else:
                        st.caption("Ce livre fait déjà partie de vos préférences.")
            if len(row["tags_clean"]):
                with st.expander("Tags"):
                    st.write(" · ".join(map(str, row["tags_clean"][:12])))
        section("Livres similaires", sparkle=True)
        books = self.covers.display(self.engine.similar(book).ids, 4, verify_budget=4)
        self.cards(books, "similar")

    def remove_from_library(self, book):
        self.library.remove(self.profile, book)
        st.session_state.pop(f"detail_rating_{self.profile}_{book}", None)

    def library_page(self):
        heading("Ma", "Vos livres et votre progression.", "bibliothèque")
        categories = {
            "Favoris": [book for book, entry in self.entries.items() if entry["favorite"]],
            "À lire": [book for book, entry in self.entries.items() if entry["status"] == "À lire"],
            "En cours": [book for book, entry in self.entries.items() if entry["status"] == "En cours"],
            "Lus": [book for book, entry in self.entries.items() if entry["status"] == "Lu"],
            "Évalués": list(self.ratings),
        }
        for column, category in zip(st.columns(len(categories)), categories):
            column.metric(category, len(categories[category]))
        changes = dict(on_change=reset_page, args=("library_page",))
        category = st.pills("Afficher", ["Tous", *categories, "Historique"], default="Tous", **changes) or "Tous"
        if category == "Historique":
            history = self.library.history(self.profile)
            if history:
                table = pd.DataFrame(history)
                table["Livre"] = table["book"].map(self.catalog["title"])
                st.dataframe(table[["Livre", "action", "date"]].rename(
                    columns={"action": "Action", "date": "Date (UTC)"}), hide_index=True, width="stretch")
            else:
                st.info("Aucune activité pour le moment.")
            return
        query, sorter = st.columns([2, 1])
        query = query.text_input("Chercher dans la bibliothèque", key="library_query", **changes)
        sort = sorter.selectbox("Trier par", SORTS, key="library_sort", **changes)
        ids = self.search.find(query, sort=sort, within=self.entries if category == "Tous" else categories[category])
        if ids:
            self.cards(paginate("library", ids), "library")
        else:
            st.info("Aucun livre ici pour le moment.")
            st.button("Explorer le catalogue", on_click=go, args=("Explorer",))

    def profile_page(self):
        heading("Mon", "Profil de lecture local.", "profil")
        with st.form(f"profile_name_{self.profile}"):
            name = st.text_input("Prénom ou pseudonyme", value=self.name, max_chars=40)
            if st.form_submit_button("Enregistrer", type="primary"):
                self.library.save_name(self.profile, name)
                st.rerun()
        with st.expander("Retrouver mon profil"):
            st.write("Gardez ce code privé pour retrouver votre bibliothèque après avoir fermé le site.")
            st.code(st.session_state.profile_code, language=None)
            with st.form("restore_profile", clear_on_submit=True):
                code = st.text_input("Votre code de récupération", type="password", max_chars=32)
                if st.form_submit_button("Restaurer le profil"):
                    profile = self.library.restore(code.strip())
                    if profile:
                        self.switch_profile(profile, code.strip())
                        st.rerun()
                    else:
                        st.error("Ce code de récupération est invalide.")
            st.button("Ouvrir un nouveau profil", key="new_profile", on_click=self.new_profile)

    def new_profile(self):
        self.switch_profile(*self.library.create())

    @staticmethod
    def switch_profile(profile, code):
        st.session_state.clear()
        st.session_state.update(profile_id=profile, profile_code=code, page="Profil")
