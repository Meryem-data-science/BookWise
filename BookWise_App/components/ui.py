import base64
from html import escape
from pathlib import Path

import streamlit as st

from engine.loader import APP
from services.search import display_genres

BRAND = APP / "assets" / "brand"
MARK = (BRAND / "icon.svg").read_text(encoding="utf-8")
STEPS = ("Bienvenue", "Genres", "Livres", "Évaluation", "Pour vous")
NAVIGATION = (
    ("Accueil", ":material/home:"), ("Explorer", ":material/explore:"),
    ("Pour vous", ":material/auto_awesome:"), ("Mes préférences", ":material/tune:"),
    ("Ma bibliothèque", ":material/menu_book:"), ("Laboratoire", ":material/science:"),
    ("Performances", ":material/bar_chart:"), ("À propos", ":material/info:"),
)


@st.cache_data(show_spinner=False)
def style():
    photo = base64.b64encode((BRAND / "hero.webp").read_bytes()).decode()
    css = (APP / "assets" / "css" / "styles.css").read_text(encoding="utf-8")
    return f"<style>{css}\n:root{{--bw-hero:url('data:image/webp;base64,{photo}')}}</style>"


def go(page, book=None):
    st.session_state.page = page
    if book is not None:
        st.session_state.detail_origin = st.session_state.get("rendered_page", "Explorer")
        if st.session_state.detail_origin == "Détails":
            st.session_state.detail_origin = "Explorer"
        st.session_state.detail_book = book


def navigation(name):
    with st.sidebar:
        st.html(f'<div class="bw-logo">{MARK}<div><b>Book<span>Wise</span></b><small>READ. DISCOVER. CONNECT.</small></div></div>')
        for position, (page, icon) in enumerate(NAVIGATION):
            if position == 5:
                st.html('<div class="bw-sidebar-sep"></div><span class="bw-nav-label">Le projet</span>')
            st.button(page, icon=icon, key=f"nav_{position}", width="stretch",
                      type="primary" if st.session_state.page == page else "secondary",
                      on_click=go, args=(page,))
    with st.container(key="bw_header"):
        search, profile = st.columns([4.75, 1.2])
        with search, st.form("global_search", border=False):
            field, submit = st.columns([4, 1.05], gap="small")
            with field:
                st.text_input("Rechercher un livre, un auteur ou un ISBN", placeholder="Rechercher un livre, un auteur ou un ISBN…",
                              label_visibility="collapsed", icon=":material/search:", key="global_query")
            with submit:
                st.form_submit_button("Rechercher", on_click=global_search, width="stretch")
        with profile:
            st.button(f"Profil · {name}" if name else "Mon profil", icon=":material/person:",
                      width="stretch", on_click=go, args=("Profil",))


def global_search():
    st.session_state.cat_query = st.session_state.global_query
    st.session_state.cat_page = 1
    go("Explorer")


def heading(text, subtitle="", accent=None, kicker=None):
    title = escape(text)
    if accent:
        title = f'{title} <span class="bw-accent">{escape(accent)}</span>'
    prefix = f'<div class="bw-kicker">{escape(kicker)}</div>' if kicker else ""
    suffix = f'<p class="bw-sub">{escape(subtitle)}</p>' if subtitle else ""
    st.html(f'{prefix}<h1 class="bw-heading">{title}</h1>{suffix}')


def section(text, sparkle=False):
    prefix = "<span aria-hidden='true'>✦</span> " if sparkle else ""
    st.html(f'<h2 class="bw-section">{prefix}{escape(text)}</h2>')


def cover_markup(url, large=False):
    if isinstance(url, Path):
        url = "data:image/jpeg;base64," + base64.b64encode(url.read_bytes()).decode()
    image = (f'<img src="{escape(url, quote=True)}" alt="" loading="lazy" '
             'referrerpolicy="no-referrer"/>') if url else f'<span class="bw-placeholder">{MARK}Couverture indisponible</span>'
    size = " large" if large else ""
    return f'<div class="bw-book-img{size}">{image}</div>'


def book_markup(row, cover):
    genres = display_genres(row["genres"])
    chip = f'<span class="bw-tag">{escape(genres[0])}</span>' if genres else ""
    rating = f'{float(row["average_rating"]):.2f}'.replace(".", ",")
    return (f'{cover_markup(cover)}<h3 class="bw-book-title">{escape(row["title"])}</h3>'
            f'<div class="bw-book-author">{escape(row["authors"])}</div>'
            f'<div class="bw-book-meta"><span><span class="bw-star" aria-hidden="true">★</span> {rating}</span>{chip}</div>')


def cards(ids, catalog, covers, library, profile, key, columns=4, reading_action=False):
    entries = library.entries(profile)
    with st.container(key=f"grid_{key}"):
        for start in range(0, len(ids), columns):
            row = st.columns(columns, gap="small")
            for column, book in zip(row, ids[start:start + columns]):
                with column, st.container(border=True, key=f"book_{key}_{book}"):
                    st.html(book_markup(catalog.loc[book], covers.get(book)))
                    favorite = bool(entries.get(book, {}).get("favorite", False))
                    buttons = st.columns([1.65, 1], gap="small")
                    with buttons[0]:
                        st.button("Détails", key=f"detail_{key}_{book}", width="stretch",
                                  on_click=go, args=("Détails", book))
                    with buttons[1]:
                        if reading_action:
                            status = entries.get(book, {}).get("status")
                            st.button("Ajouté" if status else "À lire",
                                      key=f"save_{key}_{book}", width="stretch", disabled=bool(status),
                                      help=status or "Ajouter à la liste de lecture",
                                      on_click=library.update, args=(profile, book, "status", "À lire"))
                        else:
                            st.button("♥" if favorite else "♡", key=f"favorite_{key}_{book}", width="stretch",
                                      help="Retirer des favoris" if favorite else "Ajouter aux favoris",
                                      on_click=library.toggle_favorite, args=(profile, book))


def progress(step):
    pills = []
    for number, name in enumerate(STEPS, 1):
        current = ' aria-current="step"' if number == step else ""
        done = ' class="done"' if number < step else ""
        marker = "✓" if number < step else str(number)
        pills.append(f'<li{current}{done}><span>{marker}</span> {name}</li>')
    st.html(f'<ol class="bw-step-list" aria-label="Étapes de personnalisation">{"".join(pills)}</ol>')


def stars(book, value, prefix):
    return st.segmented_control(
        "Note sur 5", [1, 2, 3, 4, 5], default=value,
        format_func=lambda note: f"{note} ★", key=f"{prefix}_{book}", width="content",
    )
