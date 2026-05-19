"""
Stacking Meta-Learner — ensemble_v2.

Replaces naive averaging (ensemble_v1) with a learned meta-model.
Uses out-of-fold base model predictions as features for a
LogisticRegression (direction) + Ridge (return) meta-learner.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import TimeSeriesSplit

import mlflow
import mlflow.sklearn

from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class StackingTrainResult:
    model_name: str
    asset_type: str
    accuracy: float
    f1: float
    run_id: str
    artifact_uri: str
    base_model_weights: dict[str, float] = field(default_factory=dict)


class StackingEnsemble:
    """Stacking meta-learner over base model predictions."""

    MODEL_FAMILY = "stacking_v2"

    def __init__(self, asset_type: str = "equity_us") -> None:
        self.asset_type = asset_type
        self.meta_clf: Optional[LogisticRegression] = None
        self.meta_reg: Optional[Ridge] = None
        self.base_model_names: list[str] = []

    def train_from_predictions(
        self,
        base_predictions: dict[str, np.ndarray],
        y_direction: np.ndarray,
        y_return: np.ndarray,
        n_splits: int = 5,
        experiment_name: Optional[str] = None,
    ) -> StackingTrainResult:
        """
        Train stacking meta-learner from base model out-of-fold predictions.

        Parameters
        ----------
        base_predictions : dict mapping model_name -> array of direction_prob values
        y_direction      : true direction labels (0/1)
        y_return         : true return values
        n_splits         : TimeSeriesSplit folds for meta-learner evaluation
        """
        self.base_model_names = sorted(base_predictions.keys())
        X_meta = np.column_stack([base_predictions[name] for name in self.base_model_names])

        mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
        mlflow.set_experiment(experiment_name or f"stacking_{self.asset_type}")

        tscv = TimeSeriesSplit(n_splits=n_splits)

        # Walk-forward evaluation of meta-learner
        all_preds, all_true = [], []
        for train_idx, val_idx in tscv.split(X_meta):
            meta_clf = LogisticRegression(max_iter=1000, C=1.0)
            meta_clf.fit(X_meta[train_idx], y_direction[train_idx])
            all_preds.extend(meta_clf.predict(X_meta[val_idx]).tolist())
            all_true.extend(y_direction[val_idx].tolist())

        accuracy = accuracy_score(all_true, all_preds)
        f1 = f1_score(all_true, all_preds, average="binary", zero_division=0)

        # Train final meta-models on all data
        with mlflow.start_run() as run:
            mlflow.log_params({"base_models": ",".join(self.base_model_names), "n_base": len(self.base_model_names)})
            mlflow.log_metrics({"accuracy": accuracy, "f1": f1})

            self.meta_clf = LogisticRegression(max_iter=1000, C=1.0)
            self.meta_clf.fit(X_meta, y_direction)
            mlflow.sklearn.log_model(self.meta_clf, "stacking_meta_clf")

            self.meta_reg = Ridge(alpha=1.0)
            self.meta_reg.fit(X_meta, y_return)
            mlflow.sklearn.log_model(self.meta_reg, "stacking_meta_reg")

            # Extract learned weights for interpretability
            weights = dict(zip(self.base_model_names, self.meta_clf.coef_[0].tolist()))

            run_id = run.info.run_id
            artifact_uri = run.info.artifact_uri

        logger.info("Stacking meta-learner trained: acc=%.4f f1=%.4f weights=%s", accuracy, f1, weights)
        return StackingTrainResult(
            model_name=f"stacking_{self.asset_type}",
            asset_type=self.asset_type,
            accuracy=accuracy,
            f1=f1,
            run_id=run_id,
            artifact_uri=artifact_uri,
            base_model_weights=weights,
        )

    def predict(self, base_predictions: dict[str, float]) -> dict:
        """
        Predict using the meta-learner.

        Parameters
        ----------
        base_predictions : dict mapping model_name -> direction_prob (single float)
        """
        if self.meta_clf is None:
            raise RuntimeError("Meta-learner not trained.")
        X = np.array([[base_predictions.get(name, 0.5) for name in self.base_model_names]])
        direction_prob = float(self.meta_clf.predict_proba(X)[0, 1])
        predicted_return = float(self.meta_reg.predict(X)[0]) if self.meta_reg else None
        confidence = abs(direction_prob - 0.5) * 2
        return {
            "direction_prob": direction_prob,
            "predicted_return": predicted_return,
            "confidence": confidence,
            "model_name": "stacking_v2",
        }

    def load(self, model_uri: str) -> bool:
        try:
            run_uri = model_uri.rsplit("/", 1)[0]
            self.meta_clf = mlflow.sklearn.load_model(f"{run_uri}/stacking_meta_clf")
            self.meta_reg = mlflow.sklearn.load_model(f"{run_uri}/stacking_meta_reg")
            logger.info("Stacking meta-learner loaded from %s", run_uri)
            return True
        except Exception as exc:
            logger.warning("Failed to load stacking model: %s", exc)
            return False


def multi_model_ensemble_predict(*predictions: dict) -> dict:
    """
    Average predictions from any number of base models to produce ensemble output.
    Replaces the 2-model-only ensemble_predict in catboost_model.py.
    """
    if not predictions:
        return {"direction_prob": 0.5, "predicted_return": None, "confidence": 0.0, "model_name": "ensemble_v1"}

    probs = [p.get("direction_prob", 0.5) for p in predictions]
    avg_prob = sum(probs) / len(probs)

    returns = [p.get("predicted_return") for p in predictions if p.get("predicted_return") is not None]
    avg_ret = sum(returns) / len(returns) if returns else None

    confidence = abs(avg_prob - 0.5) * 2

    return {
        "direction_prob": avg_prob,
        "predicted_return": avg_ret,
        "confidence": confidence,
        "model_name": "ensemble_v1",
        "n_models": len(predictions),
    }
