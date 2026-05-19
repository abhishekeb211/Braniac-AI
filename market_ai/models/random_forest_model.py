"""
Random Forest baseline model.

Bagging-based ensemble that provides diversity against gradient boosting models.
Uses scikit-learn (no new dependencies).

Target: next-day direction (binary), next-day return magnitude (regression)
Validation: walk-forward expanding window only — no lookahead.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import TimeSeriesSplit

import mlflow
import mlflow.sklearn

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
class RandomForestTrainResult:
    model_name: str
    asset_type: str
    accuracy: float
    f1: float
    run_id: str
    artifact_uri: str
    feature_importances: dict[str, float] = field(default_factory=dict)


class RandomForestModel:
    """Random Forest directional + return regression model."""

    MODEL_FAMILY = "random_forest"

    def __init__(self, asset_type: str = "equity_us") -> None:
        self.asset_type = asset_type
        self.clf: Optional[RandomForestClassifier] = None
        self.reg: Optional[RandomForestRegressor] = None
        self.feature_names: list[str] = []

    def _build_targets(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["_target_return"] = df["return_1d"].shift(-1)
        df["_target_direction"] = (df["_target_return"] > DIRECTION_THRESHOLD).astype(int)
        return df.dropna(subset=["_target_return", "_target_direction"])

    def _get_feature_cols(self, df: pd.DataFrame) -> list[str]:
        exclude = {"open", "high", "low", "close", "volume", "_target_return", "_target_direction"}
        return [c for c in df.columns if c not in exclude]

    def train(self, feature_df: pd.DataFrame, n_trials: int = 20, n_splits: int = 5,
              experiment_name: Optional[str] = None) -> RandomForestTrainResult:
        df = self._build_targets(feature_df)
        feature_cols = self._get_feature_cols(df)
        self.feature_names = feature_cols
        X = df[feature_cols].values.astype(np.float32)
        y_cls = df["_target_direction"].values
        y_reg = df["_target_return"].values

        mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
        mlflow.set_experiment(experiment_name or f"rf_{self.asset_type}")
        tscv = TimeSeriesSplit(n_splits=n_splits)
        best_params = self._optuna_search(X, y_cls, tscv, n_trials)

        all_preds, all_true = [], []
        for train_idx, val_idx in tscv.split(X):
            clf = RandomForestClassifier(**best_params, random_state=42, n_jobs=-1)
            clf.fit(X[train_idx], y_cls[train_idx])
            all_preds.extend(clf.predict(X[val_idx]).tolist())
            all_true.extend(y_cls[val_idx].tolist())

        accuracy = accuracy_score(all_true, all_preds)
        f1 = f1_score(all_true, all_preds, average="binary", zero_division=0)

        with mlflow.start_run() as run:
            mlflow.log_params(best_params)
            mlflow.log_metrics({"accuracy": accuracy, "f1": f1})
            self.clf = RandomForestClassifier(**best_params, random_state=42, n_jobs=-1)
            self.clf.fit(X, y_cls)
            mlflow.sklearn.log_model(self.clf, "rf_classifier")
            self.reg = RandomForestRegressor(**best_params, random_state=42, n_jobs=-1)
            self.reg.fit(X, y_reg)
            mlflow.sklearn.log_model(self.reg, "rf_regressor")
            importances = dict(zip(feature_cols, self.clf.feature_importances_.tolist()))
            run_id = run.info.run_id
            artifact_uri = run.info.artifact_uri

        logger.info("Random Forest training complete: asset_type=%s acc=%.4f f1=%.4f", self.asset_type, accuracy, f1)
        return RandomForestTrainResult(
            model_name=f"rf_{self.asset_type}", asset_type=self.asset_type,
            accuracy=accuracy, f1=f1, run_id=run_id, artifact_uri=artifact_uri,
            feature_importances=importances,
        )

    def load(self, model_uri: str) -> bool:
        try:
            run_uri = model_uri.rsplit("/", 1)[0]
            self.clf = mlflow.sklearn.load_model(f"{run_uri}/rf_classifier")
            self.reg = mlflow.sklearn.load_model(f"{run_uri}/rf_regressor")
            if hasattr(self.clf, "feature_names_in_"):
                self.feature_names = self.clf.feature_names_in_.tolist()
            logger.info("Random Forest models loaded from %s", run_uri)
            return True
        except Exception as exc:
            logger.warning("Failed to load Random Forest model: %s", exc)
            return False

    def predict(self, feature_row: pd.DataFrame) -> dict:
        if self.clf is None:
            raise RuntimeError("Model not trained. Call .train() first.")
        X = feature_row[self.feature_names].values.astype(np.float32)
        direction_prob = float(self.clf.predict_proba(X)[0, 1])
        predicted_return = float(self.reg.predict(X)[0]) if self.reg else None
        confidence = abs(direction_prob - 0.5) * 2
        return {"direction_prob": direction_prob, "predicted_return": predicted_return, "confidence": confidence}

    def _optuna_search(self, X: np.ndarray, y: np.ndarray, tscv: TimeSeriesSplit, n_trials: int) -> dict:
        if not _OPTUNA_AVAILABLE:
            return {"n_estimators": 300, "max_depth": 12, "min_samples_split": 5}

        def objective(trial: "optuna.Trial") -> float:
            params = {
                "n_estimators": trial.suggest_int("n_estimators", 100, 500),
                "max_depth": trial.suggest_int("max_depth", 5, 25),
                "min_samples_split": trial.suggest_int("min_samples_split", 2, 20),
                "min_samples_leaf": trial.suggest_int("min_samples_leaf", 1, 15),
                "max_features": trial.suggest_categorical("max_features", ["sqrt", "log2", None]),
            }
            scores = []
            for train_idx, val_idx in tscv.split(X):
                clf = RandomForestClassifier(**params, random_state=42, n_jobs=-1)
                clf.fit(X[train_idx], y[train_idx])
                preds = clf.predict(X[val_idx])
                scores.append(f1_score(y[val_idx], preds, average="binary", zero_division=0))
            return float(np.mean(scores))

        study = optuna.create_study(direction="maximize")
        study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
        return study.best_params
