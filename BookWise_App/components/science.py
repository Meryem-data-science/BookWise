from decimal import Decimal, ROUND_HALF_UP
import pickle

import pandas as pd
import plotly.express as px
import streamlit as st

from components.ui import heading, section
from engine.factorization import FactorModel
from engine.loader import EVALUATION, MODELS, read_json

LABELS = {
    "Hybride": "Hybride final", "Popularity": "Popularité",
    "User": "User-Based KNN", "Item": "Item-Based KNN", "Content": "Content-Based",
    "SVD": "SVD Ranking", "NMF": "NMF Ranking",
}
COLORS = ["#39E69D", "#D2F77A", "#60A5FA", "#74A991", "#FBBF24", "#B4CAC0"]


@st.cache_resource(show_spinner=False)
def factor(name, _resources):
    return FactorModel(name, _resources)


@st.cache_data(show_spinner=False)
def read_table(name, directory=EVALUATION):
    return pd.read_csv(directory / f"{name}.csv")


def chart(figure, key, percent=False):
    figure.update_layout(
        template="plotly_dark", font={"family": "Inter, sans-serif", "color": "#F5F7F6"},
        paper_bgcolor="#0B0F0E", plot_bgcolor="#0B0F0E",
        margin={"l": 10, "r": 15, "t": 28, "b": 28}, legend_title_text="",
    )
    figure.update_xaxes(gridcolor="#26382F")
    figure.update_yaxes(gridcolor="#26382F")
    if percent:
        figure.update_yaxes(tickformat=".1%")
    st.plotly_chart(figure, key=key, width="stretch", config={"displayModeBar": False})


def laboratory(engine):
    heading("Laboratoire", "Explorez les recommandations d’un profil historique Goodbooks-10k.")
    one, two, three = st.columns([1, 2, 1])
    user = one.number_input("Identifiant historique", min_value=1, max_value=int(engine.r.users.max()),
                            value=int(engine.r.users[0]), step=1)
    method = two.selectbox("Méthode", list(LABELS), format_func=LABELS.get)
    limit = three.selectbox("Taille du classement", [5, 10, 20], index=1)
    if user not in engine.r.user_index:
        st.info("Ce profil historique est absent du dataset.")
        return
    with st.expander("Historique d’entraînement"):
        history = engine.r.train.getrow(engine.r.user_index[user])
        ids = engine.r.books[history.indices]
        st.dataframe(pd.DataFrame({"Livre": engine.r.catalog.loc[ids, "title"].to_numpy(),
                                   "Note sur 5": history.data}),
                     hide_index=True, width="stretch")
    other = st.selectbox("Comparer avec", [None, *(name for name in LABELS if name != method)],
                         format_func=lambda name: LABELS[name] if name else "Aucune autre méthode")
    with st.spinner("Calcul du classement…"):
        ranking = run_method(engine, user, method)
        comparison = run_method(engine, user, other) if other else None
    if ranking is None:
        return
    if comparison is None:
        ranking_table(engine, ranking, method, limit)
    else:
        a, b = st.columns(2)
        with a:
            ranking_table(engine, ranking, method, limit)
        with b:
            ranking_table(engine, comparison, other, limit)
    if method == "Hybride":
        contribution_panel(engine, ranking, ranking.visible(limit))
    elif other == "Hybride" and comparison is not None:
        contribution_panel(engine, comparison, comparison.visible(limit))


def run_method(engine, user, method):
    factor_scores = None
    if method in {"SVD", "NMF"}:
        try:
            factor_scores = factor(method, engine.r).scores(engine.r.user_index[user])
        except ImportError:
            st.info("Installez PyTorch CPU pour les variantes Ranking. Instructions dans le README.")
            return None
        except (OSError, RuntimeError, ValueError, KeyError, pickle.UnpicklingError):
            st.error(f"Le checkpoint {LABELS[method]} est indisponible ou incompatible.")
            return None
    return engine.historical(user, method, factor_scores)


def ranking_table(engine, ranking, method, limit):
    section(LABELS[method])
    if ranking.strategy != method:
        st.caption("Ce profil n’a pas de note positive. Le moteur utilise la popularité.")
    ids = ranking.visible(limit)
    table = pd.DataFrame({
        "Rang": range(1, len(ids) + 1),
        "Livre": engine.r.catalog.loc[ids, "title"].to_numpy(),
        "Score": ranking.scores[:limit],
    })
    st.dataframe(table, hide_index=True, width="stretch", column_config={
        "Score": st.column_config.NumberColumn(format="%.5f"),
    })


def contribution_panel(engine, ranking, ids):
    section("Fusion des scores", sparkle=True)
    choice = st.selectbox("Inspecter un livre", ids, format_func=lambda b: engine.r.catalog.at[b, "title"])
    explained = ranking.explanation(choice)
    values = pd.DataFrame([
        {"Composante": LABELS[name], "Poids": weight, "Score normalisé": explained[name],
         "Contribution": weight * explained[name]}
        for name, weight in ranking.weights.items()
    ])
    st.dataframe(values, hide_index=True, width="stretch", column_config={
        "Poids": st.column_config.NumberColumn(format="percent"),
        "Score normalisé": st.column_config.NumberColumn(format="%.5f"),
        "Contribution": st.column_config.NumberColumn(format="%.5f"),
    })
    chart(px.bar(values, x="Composante", y="Contribution", color="Composante",
                 color_discrete_sequence=COLORS), "hybrid_contributions")
    with st.expander("Comment lire la normalisation Min-Max ?"):
        st.write("Sur les livres non évalués, chaque composante ramène son minimum à 0 et son maximum à 1. "
                 "Une composante constante vaut 0. Chaque score normalisé est multiplié par son poids, puis les contributions sont additionnées.")


def metric_percent(value):
    rounded = Decimal(str(round(float(value), 10))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{rounded:.2f} %"


def performance(engine):
    heading("Performances", "Résultats du protocole d’évaluation hors ligne.", "scientifiques")
    results = read_table("presentation_table")
    hybrid = results.loc[results["Model"] == "Hybrid Final"].iloc[0]
    for col, metric, value in zip(st.columns(3), ["Précision@10", "Rappel@10", "NDCG@10"], [
        metric_percent(hybrid["Precision@10 (%)"]), metric_percent(hybrid["Recall@10 (%)"]), f'{hybrid["NDCG@10"]:.4f}',
    ]):
        col.metric(metric, value.replace(".", ","))
    ranking, ratings, protocol = st.tabs(["Classement", "Prédiction de notes", "Protocole"])
    with ranking:
        score = st.radio("Métrique", ["NDCG", "Precision", "Recall"],
                         format_func=lambda value: {"NDCG": "NDCG", "Precision": "Précision", "Recall": "Rappel"}[value],
                         horizontal=True)
        limit = st.selectbox("Taille du classement", [5, 10, 20], index=1, format_func=lambda value: f"Top {value}")
        ranking_data = read_table("ranking_generalization")
        selected = ranking_data[ranking_data["K"] == limit]
        comparison = selected.melt(id_vars="Model", value_vars=[f"{score}_Validation", f"{score}_Test"],
                                   var_name="Jeu", value_name=score)
        comparison["Jeu"] = comparison["Jeu"].str.split("_").str[-1]
        chart(px.bar(comparison, x="Model", y=score, color="Jeu", barmode="group",
                     color_discrete_sequence=["#60A5FA", "#39E69D"]), "ranking_comparison", percent=score != "NDCG")
        with st.expander("Hybride · Top 5, 10 et 20"):
            by_size = ranking_data[ranking_data["Model"] == "Hybrid Final"]
            figure = px.line(by_size, x="K", y=f"{score}_Test", markers=True,
                             color_discrete_sequence=COLORS, labels={f"{score}_Test": score})
            figure.update_xaxes(tickvals=by_size["K"].tolist())
            chart(figure, "ranking_sizes", percent=score != "NDCG")
        with st.expander("Gains relatifs de l’hybride sur Test"):
            gain = read_table("hybrid_test_improvements")
            st.dataframe(gain.rename(columns={
                "Reference": "Comparaison", "Precision_gain_pct": "Précision (%)",
                "Recall_gain_pct": "Rappel (%)", "NDCG_gain_pct": "NDCG (%)",
            }), hide_index=True, width="stretch")
        with st.expander("Tous les résultats Test à K = 10"):
            st.dataframe(results.round(5).astype("string").fillna("N/A"),
                         hide_index=True, width="stretch")
    with ratings:
        metric = st.radio("Erreur", ["RMSE", "MAE"], horizontal=True)
        raw = read_table("rating_generalization")
        data = raw.melt(id_vars="Model", value_vars=[f"{metric}_Validation", f"{metric}_Test"],
                        var_name="Jeu", value_name=metric)
        data["Jeu"] = data["Jeu"].str.split("_").str[-1]
        chart(px.bar(data, x="Model", y=metric, color="Jeu", barmode="group",
                     color_discrete_sequence=["#60A5FA", "#39E69D"]), "rating_comparison")
        st.caption("N/A pour les méthodes qui produisent uniquement un classement.")
    with protocol:
        summary = read_json(EVALUATION / "project_summary.json")
        dataset, evaluation = summary["dataset"], summary["evaluation"]
        st.write(f'Entraînement sur Train, sélection sur Validation et évaluation finale sur Test. '
                 f'Le classement est évalué sur {evaluation["ranking_users"]:,} profils ; un livre est pertinent pour une note d’au moins '
                 f'{evaluation["relevance_threshold"]}/5. Les livres évalués dans Train sont exclus. Les couvertures filtrent uniquement l’affichage.'
                 .replace(",", " "))
        sections = pd.DataFrame({"Jeu": ["Train", "Validation", "Test"],
                                 "Notes": [dataset["train_ratings"], dataset["validation_ratings"], dataset["test_ratings"]]})
        chart(px.pie(sections, names="Jeu", values="Notes", hole=.56, color_discrete_sequence=COLORS), "split")
        st.subheader("Pondération de l’hybride")
        weights = pd.DataFrame([{"Composante": LABELS[name], "Poids": weight}
                                for name, weight in engine.r.hybrid["weights"].items() if weight > 0])
        chart(px.bar(weights, x="Composante", y="Poids", color="Composante", color_discrete_sequence=COLORS),
              "hybrid_weights", percent=True)
        st.subheader("Démarrage à froid")
        cold = read_table("cold_start_evaluation", directory=MODELS)
        chart(px.line(cold, x="Selected_books", y=["Precision", "Recall", "NDCG"], markers=True,
                      color_discrete_sequence=COLORS,
                      labels={"Selected_books": "Livres sélectionnés", "value": "Score"}), "cold_start")
        st.caption(f'Évaluation sur {int(cold["Users"].iloc[0]):,} profils.'.replace(",", " "))
        with st.expander("Comprendre les métriques"):
            st.markdown(
                "**RMSE** accentue les grandes erreurs de note. **MAE** mesure l’erreur absolue moyenne.\n\n"
                "**Précision@K** mesure la part de livres pertinents dans le Top K. **Rappel@K** mesure la part "
                "des livres pertinents retrouvés. **NDCG@K** donne plus de poids aux livres pertinents classés en tête."
            )


def about(engine):
    heading("À propos", accent="de BookWise")
    st.write("BookWise, un projet universitaire de découverte de livres et de recommandation personnalisée.")
    summary = read_json(EVALUATION / "project_summary.json")
    dataset = summary["dataset"]
    for col, label, count in zip(st.columns(3), ["Livres", "Profils dans le dataset", "Évaluations"],
                                 [dataset["n_books"], dataset["n_users"], dataset["total_ratings"]]):
        col.metric(label, f"{count:,}".replace(",", " "))
    with st.expander("Approches et architecture"):
        st.write("Popularité, User-Based KNN, Item-Based KNN, SVD, NMF, filtrage par contenu et hybride.")
        weights = " · ".join(f"{LABELS[name]} {value:.0%}" for name, value in engine.r.hybrid["weights"].items() if value)
        st.write(f"Hybride, après normalisation Min-Max. {weights}.")
        st.write("Pour un nouveau profil, le moteur utilise ses livres, genres et notes, ou la popularité en l’absence de préférences.")
        st.write("Streamlit gère l’interface, SciPy et scikit-learn l’inférence, Plotly les graphiques, SQLite les profils.")
    with st.expander("Limites et pistes"):
        st.write("Le catalogue et les évaluations reflètent Goodbooks-10k. Les métriques hors ligne mesurent les classements sur ce dataset. "
                 "Les couvertures dépendent des fournisseurs. Un test avec des lecteurs et un catalogue plus récent compléteraient l’évaluation.")
    st.markdown("Données sous licence CC BY-SA 4.0. [Goodbooks-10k](https://github.com/zygmuntz/goodbooks-10k)")
    team_path = MODELS.parent / "BookWise_App" / "team.json"
    team = read_json(team_path)
    if any(team.values()):
        with st.expander("Équipe"):
            for value in team.values():
                if value:
                    st.write(value)
