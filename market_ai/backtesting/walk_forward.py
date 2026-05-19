"""
Walk-forward backtesting engine.

Rules:
  - Expanding window — each fold trains on all data up to t-k, validates on t-k to t.
  - NO lookahead / NO random splits.
  - Metrics: accuracy, F1, Sharpe (signal), max drawdown, win rate.
  - Results written to the `predictions` table with a split_id.

Usage:
    engine = WalkForwardBacktest(model=lgbm_model, asset=asset, db=db)
    results = await engine.run(feature_df, n_splits=5)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Protocol

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

logger = logging.getLogger(__name__)

DIRECTION_THRESHOLD = 0.001


class TrainableModel(Protocol):
    """Minimal interface a model must implement for the backtesting engine."""

    def train(self, feature_df: pd.DataFrame, **kwargs) -> object: ...
    def predict(self, feature_row: pd.DataFrame) -> dict: ...
    asset_type: str
    feature_names: list[str]


@dataclass
class SplitResult:
    split_id: str
    n_train: int
    n_val: int
    accuracy: float
    f1: float
    sharpe: float
    max_drawdown: float
    win_rate: float
    predictions: list[dict] = field(default_factory=list)


@dataclass
class BacktestSummary:
    model_name: str
    asset_type: str
    splits: list[SplitResult] = field(default_factory=list)

    @property
    def mean_accuracy(self) -> float:
        return float(np.mean([s.accuracy for s in self.splits])) if self.splits else 0.0

    @property
    def mean_f1(self) -> float:
        return float(np.mean([s.f1 for s in self.splits])) if self.splits else 0.0

    @property
    def mean_sharpe(self) -> float:
        return float(np.mean([s.sharpe for s in self.splits])) if self.splits else 0.0

    @property
    def mean_max_drawdown(self) -> float:
        return float(np.mean([s.max_drawdown for s in self.splits])) if self.splits else 0.0

    @property
    def mean_win_rate(self) -> float:
        return float(np.mean([s.win_rate for s in self.splits])) if self.splits else 0.0


def _sharpe(returns: np.ndarray, risk_free: float = 0.0, annualise: int = 252) -> float:
    """Annualised Sharpe ratio from a daily return series."""
    excess = returns - risk_free / annualise
    std = np.std(excess)
    if std == 0:
        return 0.0
    return float(np.mean(excess) / std * np.sqrt(annualise))


def _max_drawdown(cumulative_returns: np.ndarray) -> float:
    """Maximum drawdown from a cumulative return series."""
    peak = np.maximum.accumulate(cumulative_returns)
    drawdown = (cumulative_returns - peak) / (peak + 1e-9)
    return float(np.min(drawdown))


class WalkForwardBacktest:
    """Expanding-window walk-forward backtester."""

    def __init__(self, model: TrainableModel, model_name: str) -> None:
        self.model = model
        self.model_name = model_name

    def run(
        self,
        feature_df: pd.DataFrame,
        n_splits: int = 5,
        min_train_size: int = 200,
    ) -> BacktestSummary:
        """
        Run walk-forward backtesting.

        Parameters
        ----------
        feature_df   : wide feature DataFrame from FeatureBuilder.load_wide()
        n_splits     : number of validation folds
        min_train_size : minimum rows in first training window

        Returns
        -------
        BacktestSummary
        """
        logger.info(
            "[START] WalkForwardBacktest.run | model=%s, n_splits=%s, min_train_size=%s, shape=%s",
            self.model_name, n_splits, min_train_size, feature_df.shape if hasattr(feature_df, "shape") else "N/A"
        )
        try:
            df = feature_df.copy()
            df["_target_return"] = df["return_1d"].shift(-1) if "return_1d" in df.columns else np.nan
            df["_target_direction"] = (df["_target_return"] > DIRECTION_THRESHOLD).astype(int)
            df = df.dropna(subset=["_target_return", "_target_direction"])

            n = len(df)
            if n < min_train_size + n_splits * 20:
                logger.warning(
                    "Not enough data for %d splits (have %d rows). Reducing to 1 split.", n_splits, n
                )
                n_splits = 1

            fold_size = (n - min_train_size) // n_splits
            summary = BacktestSummary(model_name=self.model_name, asset_type=self.model.asset_type)

            for fold in range(n_splits):
                train_end = min_train_size + fold * fold_size
                val_end   = train_end + fold_size if fold < n_splits - 1 else n

                train_df = df.iloc[:train_end]
                val_df   = df.iloc[train_end:val_end]

                if len(val_df) < 5:
                    continue

                # Train on expanding window
                try:
                    self.model.train(train_df, n_trials=10, n_splits=3)
                except Exception as exc:
                    logger.warning("Train failed for fold %d: %s", fold, exc)
                    continue

                # Validate
                preds_cls, trues_cls, signal_returns = [], [], []
                per_row_preds = []

                for i, (ts, row) in enumerate(val_df.iterrows()):
                    # Need context rows for prediction — use last 100 from train + prior val rows
                    context = pd.concat([train_df.tail(100), val_df.iloc[:i]])
                    if len(context) < 2:
                        continue
                    try:
                        pred = self.model.predict(context)
                    except Exception:
                        continue

                    direction_pred = 1 if pred["direction_prob"] > 0.5 else 0
                    true_direction = int(row["_target_direction"])
                    true_return    = float(row["_target_return"])

                    preds_cls.append(direction_pred)
                    trues_cls.append(true_direction)

                    # Signal return: +1 if predicted up, -1 if predicted down
                    signal_ret = true_return if direction_pred == 1 else -true_return
                    signal_returns.append(signal_ret)

                    per_row_preds.append({
                        "prediction_date": ts,
                        "direction_prob": pred["direction_prob"],
                        "predicted_return": pred.get("predicted_return"),
                        "confidence": pred.get("confidence"),
                        "true_direction": true_direction,
                        "true_return": true_return,
                    })

                if not preds_cls:
                    continue

                acc   = accuracy_score(trues_cls, preds_cls)
                f1    = f1_score(trues_cls, preds_cls, average="binary", zero_division=0)
                rets  = np.array(signal_returns)
                cum   = np.cumprod(1 + rets)
                sharpe = _sharpe(rets)
                mdd    = _max_drawdown(cum)
                win    = float(np.mean(np.array(rets) > 0))

                split_id = f"fold_{fold:02d}"
                split = SplitResult(
                    split_id=split_id,
                    n_train=len(train_df),
                    n_val=len(val_df),
                    accuracy=acc,
                    f1=f1,
                    sharpe=sharpe,
                    max_drawdown=mdd,
                    win_rate=win,
                    predictions=per_row_preds,
                )
                summary.splits.append(split)
                logger.info(
                    "WalkForward fold=%d  acc=%.4f  f1=%.4f  sharpe=%.4f  mdd=%.4f  win=%.4f",
                    fold, acc, f1, sharpe, mdd, win,
                )

            logger.info(
                "[SUCCESS] WalkForwardBacktest completed for model=%s. Splits: %d, Mean Accuracy: %.4f",
                self.model_name, len(summary.splits), summary.mean_accuracy
            )
            return summary

        except Exception as exc:
            logger.error(
                "[CRITICAL FAILURE] WalkForwardBacktest.run failed unexpectedly for model_name=%s. Details: %s",
                self.model_name, str(exc), exc_info=True
            )
            return BacktestSummary(model_name=self.model_name, asset_type=self.model.asset_type)
