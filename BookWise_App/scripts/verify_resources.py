"""Vérifie l’intégrité des ressources et les classements de référence."""

import argparse
import hashlib
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.factorization import FactorModel
from engine.loader import MODELS, ROOT, Resources, read_json
from engine.recommend import Engine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factors", action="store_true", help="Vérifier les checkpoints Ranking avec PyTorch")
    args = parser.parse_args()

    for artifact in read_json(MODELS / "manifest.json")["files"]:
        path = MODELS / artifact["File"]
        with path.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        if digest != artifact["SHA256"]:
            raise SystemExit(f"Empreinte différente : {path.name}")
    print("Empreintes du manifeste conformes.")

    started = perf_counter()
    engine = Engine(Resources())
    print(f"Chargement : {perf_counter() - started:.3f} s")
    for name in ("bookwise_data", "knn_final", "content_final", "svd_final", "nmf_final"):
        with np.load(ROOT / name / "ids_mapping.npz", allow_pickle=False) as mapping:
            if not (np.array_equal(mapping["user_ids"], engine.r.users)
                    and np.array_equal(mapping["book_ids"], engine.r.books)):
                raise SystemExit(f"Correspondance des identifiants différente dans {name}")
    print(f"Train {engine.r.train.shape}, KNN {engine.r.graph.shape}, contenu {engine.r.content.shape}.")
    for example in read_json(MODELS / "reference_recommendations.json"):
        started = perf_counter()
        parameters = example["parameters"]
        ranking = (engine.historical(parameters["user_id"]) if "user_id" in parameters
                   else engine.cold_start(**parameters))
        if ranking.visible(10) != example["recommended_books"]:
            raise SystemExit(f"Référence différente : {example['scenario']}")
        print(f"{example['scenario']} : conforme ({perf_counter() - started:.3f} s).")
    if args.factors:
        for method in ("SVD", "NMF"):
            scores = FactorModel(method, engine.r).scores(0)
            if not np.isfinite(scores).all():
                raise SystemExit(f"Scores {method} invalides")
            print(f"{method} Ranking : {len(scores)} scores CPU valides.")


if __name__ == "__main__":
    main()
