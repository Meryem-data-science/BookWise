import numpy as np
import pandas as pd
import pytest

from engine.factorization import FactorModel
from engine.loader import EVALUATION, MODELS, ROOT, read_json
from engine.recommend import minmax


@pytest.mark.parametrize("case", read_json(MODELS / "reference_recommendations.json"),
                         ids=lambda case: case["scenario"])
def test_scientific_references(engine, case):
    params = case["parameters"]
    ranking = engine.historical(params["user_id"]) if "user_id" in params else engine.cold_start(**params)
    assert ranking.visible(10) == case["recommended_books"]


def test_dimensions_and_mappings(engine):
    r = engine.r
    assert r.train.shape == (53424, 10000)
    assert r.train.nnz == 4781045
    assert r.content.shape == (10000, 27978)
    assert r.graph.shape == (10000, 10000)
    assert np.array_equal(r.catalog.index, r.books)
    with np.load(ROOT / "content_final" / "ids_mapping.npz") as mapping:
        np.testing.assert_array_equal(r.books, mapping["book_ids"])
        np.testing.assert_array_equal(r.users, mapping["user_ids"])


def test_normalization_hybrid_and_ties(engine):
    np.testing.assert_allclose(minmax([3, 5, 7]), [0, .5, 1])
    np.testing.assert_array_equal(minmax([1, 1]), [0, 0])
    assert minmax([]).size == 0
    with pytest.raises(ValueError):
        minmax([0, np.nan])
    ranking = engine.historical(1)
    assert ranking.weights == {"User": .35, "Content": .35, "Item": .2, "Popularity": .1}
    np.testing.assert_allclose(ranking.scores, sum(
        ranking.weights[name] * part for name, part in ranking.components.items()
    ))
    assert all(np.min(scores) == 0 and np.max(scores) == 1 for scores in ranking.components.values())
    history = engine.r.train.getrow(engine.r.user_index[1])
    assert not set(ranking.ids) & set(engine.r.books[history.indices])
    assert len(ranking.ids) == len(set(ranking.ids))
    expected = sorted(engine.r.books.tolist(), key=lambda b: (-engine.r.counts[engine.r.book_index[b]], b))
    assert engine.cold_start().visible(30) == expected[:30]


def test_hybrid_redistributes_missing_content(engine):
    counts = np.asarray((engine.r.train >= 4).sum(axis=1)).ravel()
    user = int(engine.r.users[np.flatnonzero(counts == 0)[0]])
    ranking = engine.historical(user)
    assert "Content" not in ranking.weights
    assert pytest.approx(sum(ranking.weights.values())) == 1
    assert ranking.weights["User"] == pytest.approx(.35 / .65)


@pytest.mark.parametrize("count", [0, 1, 3, 5, 10])
def test_new_reader_sizes(engine, count):
    selected = list(range(1, count + 1))
    ranking = engine.cold_start(selected_books=selected)
    assert ranking.strategy == ("Similarité de contenu" if count else "Popularité")
    for limit in (5, 10, 20):
        ids = ranking.visible(limit)
        assert len(ids) == len(set(ids)) == limit
        assert not set(ids) & set(selected)


def test_genres_and_ratings(engine):
    assert engine.cold_start(selected_genres=["Fantasy"]).strategy == "Genres préférés"
    assert engine.cold_start(selected_books=[1], selected_genres=["Fantasy"]).weights == {"Contenu": .5, "Genres": .5}
    assert engine.cold_start(selected_books=[1], ratings={1: 2}).strategy == "Popularité"
    assert engine.cold_start([1], ratings={1: 5}).visible(10) != engine.cold_start([1], ratings={1: 2}).visible(10)
    with pytest.raises(ValueError):
        engine.cold_start(ratings={1: 6})
    with pytest.raises(ValueError):
        engine.cold_start(selected_genres=["unknown"])
    with pytest.raises(ValueError):
        engine.cold_start(selected_books=[0])


@pytest.mark.parametrize("model", ["user-based_knn", "item-based_knn", "svd_ranking_test", "nmf_ranking_test"])
def test_predictions_against_saved_test_samples(engine, model):
    test = pd.read_parquet(ROOT / "knn_final" / "test_ratings.parquet")
    expected = np.load(EVALUATION / f"{model}_predictions.npy", mmap_mode="r")
    if model.startswith(("svd", "nmf")):
        pytest.importorskip("torch")
        factor = FactorModel(model[:3].upper(), engine.r)
    for profile in (1, 2, 3, 42, 100):
        matching = np.flatnonzero(test["user_id"].to_numpy() == profile)
        assert len(matching)
        user = engine.r.user_index[profile]
        indices = test.iloc[matching]["book_id"].map(engine.r.book_index).to_numpy()
        if model == "user-based_knn":
            scores = engine._user_scores(user)
        elif model == "item-based_knn":
            scores = engine._item_scores(user, engine.r.train.getrow(user))
        else:
            scores = np.clip(factor.scores(user), 1, 5)
        np.testing.assert_allclose(scores[indices], expected[matching], atol=2e-6, rtol=0)


def test_dashboard_metrics_match_original_test(engine):
    table = pd.read_csv(EVALUATION / "presentation_table.csv").set_index("Model")
    model = table.loc["Hybrid Final"]
    summary = read_json(EVALUATION / "project_summary.json")
    result = next(row for row in summary["best_recommendation_model"]["test_results"] if row["K"] == 10)
    assert model["Precision@10 (%)"] == pytest.approx(100 * result["Precision"])
    assert model["Recall@10 (%)"] == pytest.approx(100 * result["Recall"])
    assert model["NDCG@10"] == pytest.approx(result["NDCG"])
    assert pd.isna(model["RMSE"])
    assert engine.r.hybrid["evaluation_set"] == "Validation"
