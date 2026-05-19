"""
CatBoost baseline model.

Mirrors the LightGBM model interface.
CatBoost handles categorical features (exchange, asset_type) natively.

Ensemble note: after both models are trained, average their direction_prob
outputs to create ensemble_v1 predictions.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import TimeSeriesSplit

import mlflow

try:
    from catboost import CatBoostClassifier, CatBoostRegressor  # type: ignore
    _CB_AVAILABLE = True
except ImportError:
    _CB_AVAILABLE = False

try:
    import optuna  # type: ignore
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    _OPTUNA_AVAILABLE = True
except ImportError:
    _OPTUNA_AVAILABLE = False

from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

DIRECTION_THRESHOLD = 0.001


@dataclass
class CatBoostTrainResult:
    model_name: str
    asset_type: str
    accuracy: float
    f1: float
    run_id: str
    artifact_uri: str
    feature_importances: dict[str, float] = field(default_factory=dict)


class CatBoostModel:
    """CatBoost directional + return regression model."""

    MODEL_FAMILY = "catboost"

    def __init__(self, asset_type: str = "equity_us") -> None:
        if not _CB_AVAILABLE:
            raise ImportError("catboost is not installed. Run: pip install catboost")
        self.asset_type = asset_type
        self.clf: Optional[CatBoostClassifier] = None
        self.reg: Optional[CatBoostRegressor] = None
        self.feature_names: list[str] = []

    def _build_targets(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["_target_return"] = df["return_1d"].shift(-1)
        df["_target_direction"] = (df["_target_return"] > DIRECTION_THRESHOLD).astype(int)
        return df.dropna(subset=["_target_return", "_target_direction"])

    def _get_feature_cols(self, df: pd.DataFrame) -> list[str]:
        exclude = {"open", "high", "low", "close", "volume", "_target_return", "_target_direction"}
        return [c for c in df.columns if c not in exclude]

    def train(
        self,
        feature_df: pd.DataFrame,
        n_trials: int = 20,
        n_splits: int = 5,
        experiment_name: Optional[str] = None,
    ) -> CatBoostTrainResult:
        df = self._build_targets(feature_df)
        feature_cols = self._get_feature_cols(df)
        self.feature_names = feature_cols

        X = df[feature_cols].values.astype(np.float32)
        y_cls = df["_target_direction"].values
        y_reg = df["_target_return"].values

        mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
        exp_name = experiment_name or f"catboost_{self.asset_type}"
        mlflow.set_experiment(exp_name)

        tscv = TimeSeriesSplit(n_splits=n_splits)
        best_params = self._optuna_search(X, y_cls, tscv, n_trials)

        # Walk-forward evaluation
        all_preds, all_true = [], []
        for train_idx, val_idx in tscv.split(X):
            clf = CatBoostClassifier(**best_params, verbose=0, random_seed=42)
            clf.fit(X[train_idx], y_cls[train_idx], eval_set=(X[val_idx], y_cls[val_idx]))
            all_preds.extend(clf.predict(X[val_idx]).tolist())
            all_true.extend(y_cls[val_idx].tolist())

        accuracy = accuracy_score(all_true, all_preds)
        f1 = f1_score(all_true, all_preds, average="binary", zero_division=0)

        with mlflow.start_run() as run:
            mlflow.log_params(best_params)
            mlflow.log_metrics({"accuracy": accuracy, "f1": f1})

            self.clf = CatBoostClassifier(**best_params, verbose=0, random_seed=42)
            self.clf.fit(X, y_cls)
            mlflow.catboost.log_model(self.clf, "cb_classifier")

            self.reg = CatBoostRegressor(**best_params, verbose=0, random_seed=42)
            self.reg.fit(X, y_reg)
            mlflow.catboost.log_model(self.reg, "cb_regressor")

            importances = dict(zip(feature_cols, self.clf.get_feature_importance().tolist()))
            run_id = run.info.run_id
            artifact_uri = run.info.artifact_uri

        logger.info(
            "CatBoost training complete: asset_type=%s accuracy=%.4f f1=%.4f",
            self.asset_type, accuracy, f1,
        )
        return CatBoostTrainResult(
            model_name=f"catboost_{self.asset_type}",
            asset_type=self.asset_type,
            accuracy=accuracy,
            f1=f1,
            run_id=run_id,
            artifact_uri=artifact_uri,
            feature_importances=importances,
        )

    def load(self, model_uri: str) -> bool:
        """Load from MLflow."""
        try:
            import mlflow.catboost
            run_uri = model_uri.rsplit("/", 1)[0]
            self.clf = mlflow.catboost.load_model(f"{run_uri}/cb_classifier")
            self.reg = mlflow.catboost.load_model(f"{run_uri}/cb_regressor")
            self.feature_names = self.clf.feature_names_
            logger.info("CatBoost models loaded from %s", run_uri)
            return True
        except Exception as exc:
            logger.warning("Failed to load CatBoost model: %s", exc)
            return False

    def predict(self, feature_row: pd.DataFrame) -> dict:
        if self.clf is None:
            raise RuntimeError("Model not trained. Call .train() first.")
        X = feature_row[self.feature_names].values.astype(np.float32)
        direction_prob = float(self.clf.predict_proba(X)[0, 1])
        predicted_return = float(self.reg.predict(X)[0]) if self.reg else None
        confidence = abs(direction_prob - 0.5) * 2
        return {
            "direction_prob": direction_prob,
            "predicted_return": predicted_return,
            "confidence": confidence,
        }

    def _optuna_search(
        self,
        X: np.ndarray,
        y: np.ndarray,
        tscv: TimeSeriesSplit,
        n_trials: int,
    ) -> dict:
        if not _OPTUNA_AVAILABLE:
            return {"iterations": 300, "learning_rate": 0.05, "depth": 6}

        def objective(trial: "optuna.Trial") -> float:
            params = {
                "iterations": trial.suggest_int("iterations", 100, 500),
                "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
                "depth": trial.suggest_int("depth", 4, 10),
                "l2_leaf_reg": trial.suggest_float("l2_leaf_reg", 1.0, 10.0),
                "bagging_temperature": trial.suggest_float("bagging_temperature", 0.0, 1.0),
                "random_strength": trial.suggest_float("random_strength", 0.0, 1.0),
            }
            scores = []
            for train_idx, val_idx in tscv.split(X):
                clf = CatBoostClassifier(**params, verbose=0, random_seed=42)
                clf.fit(X[train_idx], y[train_idx])
                preds = clf.predict(X[val_idx])
                scores.append(f1_score(y[val_idx], preds, average="binary", zero_division=0))
            return float(np.mean(scores))

        study = optuna.create_study(direction="maximize")
        study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
        return study.best_params


def ensemble_predict(lgbm_pred: dict, catboost_pred: dict) -> dict:
    """
    Average predictions from LightGBM and CatBoost to produce ensemble_v1.
    """
    lgbm_prob = lgbm_pred.get("direction_prob", 0.5)
    cb_prob   = catboost_pred.get("direction_prob", 0.5)
    avg_prob  = (lgbm_prob + cb_prob) / 2.0

    lgbm_ret = lgbm_pred.get("predicted_return")
    cb_ret   = catboost_pred.get("predicted_return")
    avg_ret  = None
    if lgbm_ret is not None and cb_ret is not None:
        avg_ret = (lgbm_ret + cb_ret) / 2.0

    confidence = abs(avg_prob - 0.5) * 2

    return {
        "direction_prob": avg_prob,
        "predicted_return": avg_ret,
        "confidence": confidence,
        "model_name": "ensemble_v1",
    }
