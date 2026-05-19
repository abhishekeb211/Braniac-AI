"""
LightGBM baseline model.

Target: next-day direction (binary: 1=up, 0=down/flat)
        next-day return magnitude (regression)

Validation: walk-forward expanding window only — no lookahead.
Hyperparameter tuning: Optuna.
Artifacts: logged to MLflow + MinIO.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import TimeSeriesSplit

import mlflow
import mlflow.lightgbm

try:
    import lightgbm as lgb   # type: ignore
    _LGB_AVAILABLE = True
except ImportError:
    _LGB_AVAILABLE = False

try:
    import optuna             # type: ignore
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    _OPTUNA_AVAILABLE = True
except ImportError:
    _OPTUNA_AVAILABLE = False

from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

DIRECTION_THRESHOLD = 0.001   # returns above +0.1% = "up"


@dataclass
class LGBMTrainResult:
    model_name: str
    asset_type: str
    accuracy: float
    f1: float
    run_id: str
    artifact_uri: str
    feature_importances: dict[str, float] = field(default_factory=dict)


class LGBMModel:
    """LightGBM directional + return regression model."""

    MODEL_FAMILY = "lgbm"

    def __init__(self, asset_type: str = "equity_us") -> None:
        if not _LGB_AVAILABLE:
            raise ImportError("lightgbm is not installed. Run: pip install lightgbm")
        self.asset_type = asset_type
        self.clf: Optional[lgb.LGBMClassifier] = None
        self.reg: Optional[lgb.LGBMRegressor] = None
        self.feature_names: list[str] = []

    def _build_targets(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add target columns to a feature DataFrame."""
        df = df.copy()
        # Forward return (next day close-to-close)
        df["_target_return"] = df["return_1d"].shift(-1)
        df["_target_direction"] = (df["_target_return"] > DIRECTION_THRESHOLD).astype(int)
        # Drop last row (no future return available)
        return df.dropna(subset=["_target_return", "_target_direction"])

    def _get_feature_cols(self, df: pd.DataFrame) -> list[str]:
        """Return feature column names (exclude internal target/OHLCV columns)."""
        exclude = {
            "open", "high", "low", "close", "volume",
            "_target_return", "_target_direction",
        }
        return [c for c in df.columns if c not in exclude]

    def train(
        self,
        feature_df: pd.DataFrame,
        n_trials: int = 30,
        n_splits: int = 5,
        experiment_name: Optional[str] = None,
    ) -> LGBMTrainResult:
        """
        Train LightGBM on walk-forward splits with Optuna tuning.

        Parameters
        ----------
        feature_df   : pd.DataFrame — wide feature frame from FeatureBuilder.load_wide()
        n_trials     : int — Optuna hyperparameter search trials
        n_splits     : int — TimeSeriesSplit folds
        experiment_name : str — MLflow experiment name

        Returns
        -------
        LGBMTrainResult
        """
        df = self._build_targets(feature_df)
        feature_cols = self._get_feature_cols(df)
        self.feature_names = feature_cols

        X = df[feature_cols].values
        y_cls = df["_target_direction"].values
        y_reg = df["_target_return"].values

        mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
        exp_name = experiment_name or f"lgbm_{self.asset_type}"
        mlflow.set_experiment(exp_name)

        tscv = TimeSeriesSplit(n_splits=n_splits)

        # ── Optuna hyperparameter search ──────────────────────────────────────
        best_params = self._optuna_search(X, y_cls, tscv, n_trials)

        # ── Final walk-forward evaluation ─────────────────────────────────────
        all_preds, all_true = [], []
        for train_idx, val_idx in tscv.split(X):
            X_train, X_val = X[train_idx], X[val_idx]
            y_train, y_val = y_cls[train_idx], y_cls[val_idx]
            clf = lgb.LGBMClassifier(**best_params, verbose=-1)
            clf.fit(X_train, y_train, eval_set=[(X_val, y_val)])
            all_preds.extend(clf.predict(X_val).tolist())
            all_true.extend(y_val.tolist())

        accuracy = accuracy_score(all_true, all_preds)
        f1 = f1_score(all_true, all_preds, average="binary", zero_division=0)

        # ── Train final model on all data ─────────────────────────────────────
        with mlflow.start_run() as run:
            mlflow.log_params(best_params)
            mlflow.log_metrics({"accuracy": accuracy, "f1": f1})

            self.clf = lgb.LGBMClassifier(**best_params, verbose=-1)
            self.clf.fit(X, y_cls)
            mlflow.lightgbm.log_model(self.clf, "lgbm_classifier")

            self.reg = lgb.LGBMRegressor(**best_params, verbose=-1)
            self.reg.fit(X, y_reg)
            mlflow.lightgbm.log_model(self.reg, "lgbm_regressor")

            importances = dict(
                zip(feature_cols, self.clf.feature_importances_.tolist())
            )
            run_id = run.info.run_id
            artifact_uri = run.info.artifact_uri

        logger.info(
            "LightGBM training complete: asset_type=%s accuracy=%.4f f1=%.4f",
            self.asset_type, accuracy, f1,
        )
        return LGBMTrainResult(
            model_name=f"lgbm_{self.asset_type}",
            asset_type=self.asset_type,
            accuracy=accuracy,
            f1=f1,
            run_id=run_id,
            artifact_uri=artifact_uri,
            feature_importances=importances,
        )

    def load(self, model_uri: str) -> bool:
        """
        Load classifier and regressor from MLflow.

        Parameters
        ----------
        model_uri : str — e.g. 'runs:/<run_id>/lgbm_classifier'
        """
        try:
            import mlflow.lightgbm
            # Base URI is the run, we append the artifact names
            run_uri = model_uri.rsplit("/", 1)[0]
            self.clf = mlflow.lightgbm.load_model(f"{run_uri}/lgbm_classifier")
            self.reg = mlflow.lightgbm.load_model(f"{run_uri}/lgbm_regressor")
            # Reload feature names from the loaded model if possible
            self.feature_names = self.clf.feature_name_
            logger.info("LGBM models loaded from %s", run_uri)
            return True
        except Exception as exc:
            logger.warning("Failed to load LGBM model from %s: %s", model_uri, exc)
            return False

    def predict(self, feature_row: pd.DataFrame) -> dict:
        """
        Return prediction dict for a single row of features.

        Returns
        -------
        dict with keys: direction_prob (P(up)), predicted_return, confidence
        """
        if self.clf is None:
            raise RuntimeError("Model not trained. Call .train() first.")
        X = feature_row[self.feature_names].values
        direction_prob = float(self.clf.predict_proba(X)[0, 1])
        predicted_return = float(self.reg.predict(X)[0]) if self.reg else None
        confidence = abs(direction_prob - 0.5) * 2  # 0=uncertain, 1=certain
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
            logger.warning("optuna not installed — using default LightGBM params")
            return {"n_estimators": 200, "learning_rate": 0.05, "num_leaves": 31}

        def objective(trial: "optuna.Trial") -> float:
            params = {
                "n_estimators": trial.suggest_int("n_estimators", 100, 500),
                "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
                "num_leaves": trial.suggest_int("num_leaves", 20, 100),
                "min_child_samples": trial.suggest_int("min_child_samples", 10, 50),
                "subsample": trial.suggest_float("subsample", 0.6, 1.0),
                "colsample_bytree": trial.suggest_float("colsample_bytree", 0.6, 1.0),
                "reg_alpha": trial.suggest_float("reg_alpha", 1e-4, 1.0, log=True),
                "reg_lambda": trial.suggest_float("reg_lambda", 1e-4, 1.0, log=True),
                "verbose": -1,
            }
            scores = []
            for train_idx, val_idx in tscv.split(X):
                clf = lgb.LGBMClassifier(**params)
                clf.fit(X[train_idx], y[train_idx])
                preds = clf.predict(X[val_idx])
                scores.append(f1_score(y[val_idx], preds, average="binary", zero_division=0))
            return float(np.mean(scores))

        study = optuna.create_study(direction="maximize")
        study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
        return study.best_params
