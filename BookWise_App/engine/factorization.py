"""Inférence CPU des checkpoints Ranking de la phase 10."""

import numpy as np

from engine.loader import ROOT, read_json


class FactorModel:
    def __init__(self, name, resources):
        import torch

        if name not in {"SVD", "NMF"}:
            raise ValueError("Modèle de factorisation inconnu.")
        directory = ROOT / f"{name.lower()}_final"
        config = read_json(directory / f"{name.lower()}_config.json")
        with np.load(directory / "ids_mapping.npz", allow_pickle=False) as mapping:
            if not (np.array_equal(mapping["book_ids"], resources.books)
                    and np.array_equal(mapping["user_ids"], resources.users)):
                raise ValueError(f"Identifiants incompatibles pour {name}.")
        checkpoint = torch.load(
            directory / f"{name.lower()}_ranking_model.pt", map_location="cpu", weights_only=True,
        )
        expected_epoch = config["ranking_epoch"] if name == "SVD" else config["ranking_model"]["epoch"]
        state = checkpoint["model_state_dict"]
        self.users = state["user_factors.weight"]
        self.items = state["item_factors.weight"]
        self.bias = None
        if (
            checkpoint["epoch"] != expected_epoch
            or tuple(self.users.shape) != (len(resources.users), config["n_factors"])
            or tuple(self.items.shape) != (len(resources.books), config["n_factors"])
            or not (torch.isfinite(self.users).all() and torch.isfinite(self.items).all())
            or (name == "NMF" and ((self.users < 0).any() or (self.items < 0).any()))
        ):
            raise ValueError(f"Checkpoint {name} Ranking incompatible.")
        if name == "SVD":
            self.bias = state["global_mean"], state["user_bias.weight"].ravel(), state["item_bias.weight"].ravel()
            if not all(torch.isfinite(values).all() for values in self.bias):
                raise ValueError("Biais SVD invalides.")

    def scores(self, user_index):
        scores = (self.users[user_index:user_index + 1] @ self.items.T).ravel()
        if self.bias is not None:
            global_mean, users, items = self.bias
            scores = global_mean + users[user_index] + items + scores
        return scores.numpy()
