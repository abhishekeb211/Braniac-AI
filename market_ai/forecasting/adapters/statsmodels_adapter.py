"""Forecast adapter wrapping ``statsmodels`` ARIMA (optional).

Uses ``statsmodels.tsa.arima.model.ARIMA`` with default order (1,1,1).
Returns a ``ForecastResult`` with predictions and 95 % confidence bounds.
"""

from __future__ import annotations

import pandas as pd

from market_ai.forecasting.adapters.base import (
    ForecastResult,
    OptionalForecastEngineAdapter,
)


class StatsmodelsAdapter(OptionalForecastEngineAdapter):
    """Adapter for ``statsmodels`` ARIMA forecasting."""

    engine_name = "statsmodels"
    dependency_name = "statsmodels"

    def __init__(self, order: tuple[int, int, int] = (1, 1, 1)) -> None:
        self.order = order

    def forecast(self, series: pd.Series, horizon: int) -> ForecastResult:
        self.require_available()
        from statsmodels.tsa.arima.model import ARIMA  # type: ignore

        model = ARIMA(series.dropna(), order=self.order)
        fitted = model.fit()
        forecast_obj = fitted.get_forecast(steps=horizon)
        predictions = forecast_obj.predicted_mean
        ci = forecast_obj.conf_int(alpha=0.05)

        return ForecastResult(
            engine=self.engine_name,
            predictions=predictions,
            lower_bound=ci.iloc[:, 0],
            upper_bound=ci.iloc[:, 1],
        )
