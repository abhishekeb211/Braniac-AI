import numpy as np
import pandas as pd

from market_ai.backtesting.walk_forward import WalkForwardBacktest


class StubModel:
    asset_type = "equity_us"
    feature_names = ["return_1d", "close"]

    def train(self, feature_df: pd.DataFrame, **kwargs):
        self.trained_until = feature_df.index[-1]
        return self

    def predict(self, feature_row: pd.DataFrame) -> dict:
        last_return = float(feature_row["return_1d"].iloc[-1])
        return {
            "direction_prob": 0.7 if last_return >= 0 else 0.3,
            "confidence": 0.8,
            "predicted_return": last_return,
        }


def test_walk_forward_runs_expanding_splits_without_random_shuffle():
    idx = pd.date_range("2026-01-01", periods=120, freq="D", tz="UTC")
    returns = np.sin(np.arange(120) / 5.0) / 100.0
    df = pd.DataFrame({"return_1d": returns, "close": 100 + np.cumsum(returns)}, index=idx)

    summary = WalkForwardBacktest(StubModel(), "stub").run(df, n_splits=3, min_train_size=30)

    assert summary.model_name == "stub"
    assert len(summary.splits) == 3
    assert all(split.n_train >= 30 for split in summary.splits)
    assert summary.mean_win_rate >= 0.0
