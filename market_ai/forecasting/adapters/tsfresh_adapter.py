"""Feature-extraction adapter wrapping ``tsfresh`` (optional).

``tsfresh`` automatically extracts hundreds of statistical time-series features
from a multivariate DataFrame.  This adapter reshapes the OHLCV input into the
``tsfresh`` long-format expectation and returns the extracted feature table.

The ``column_id`` parameter identifies which column marks the per-series
grouping key (default: ``"asset_id"`` as added by the adapter before calling
tsfresh).
"""

from __future__ import annotations

import pandas as pd

from market_ai.forecasting.adapters.base import (
    OptionalFeatureExtractionAdapter,
)


class TsfreshAdapter(OptionalFeatureExtractionAdapter):
    """Adapter for ``tsfresh`` automated feature extraction."""

    engine_name = "tsfresh"
    dependency_name = "tsfresh"

    def extract_features(
        self, ohlcv: pd.DataFrame, column_id: str = "asset_id"
    ) -> pd.DataFrame:
        self.require_available()
        from tsfresh import extract_features  # type: ignore
        from tsfresh.utilities.dataframe_functions import impute  # type: ignore

        df = ohlcv[["open", "high", "low", "close", "volume"]].copy()
        df = df.reset_index()
        df.rename(columns={df.columns[0]: "time"}, inplace=True)

        # tsfresh requires a column_id; add a constant if not present
        if column_id not in df.columns:
            df[column_id] = 0

        features = extract_features(
            df,
            column_id=column_id,
            column_sort="time",
            disable_progressbar=True,
        )
        impute(features)
        return features
