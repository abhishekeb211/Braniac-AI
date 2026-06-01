"""Forecast adapter wrapping ``prophet`` (optional).

Wraps the ``prophet`` library (Meta Prophet).  The adapter converts the input
``pd.Series`` into the ``ds/y`` DataFrame format Prophet expects, fits a model,
and returns a ``ForecastResult`` with predictions and 80 % uncertainty bounds.
"""

from __future__ import annotations

import pandas as pd

from market_ai.forecasting.adapters.base import (
    ForecastResult,
    OptionalForecastEngineAdapter,
)


class ProphetAdapter(OptionalForecastEngineAdapter):
    """Adapter for Meta Prophet seasonal forecasting."""

    engine_name = "prophet"
    dependency_name = "prophet"

    def forecast(self, series: pd.Series, horizon: int) -> ForecastResult:
        self.require_available()
        from prophet import Prophet  # type: ignore

        df = pd.DataFrame({"ds": series.index, "y": series.values})
        if not pd.api.types.is_datetime64_any_dtype(df["ds"]):
            df["ds"] = pd.to_datetime(df["ds"])

        model = Prophet(interval_width=0.80, daily_seasonality=False)
        model.fit(df)

        future = model.make_future_dataframe(periods=horizon)
        forecast = model.predict(future)

        tail = forecast.tail(horizon)
        predictions = tail["yhat"].values
        lower = tail["yhat_lower"].values
        upper = tail["yhat_upper"].values

        future_idx = pd.date_range(
            start=series.index[-1], periods=horizon + 1, freq=pd.infer_freq(series.index) or "B"
        )[1:]

        return ForecastResult(
            engine=self.engine_name,
            predictions=pd.Series(predictions, index=future_idx, name="yhat"),
            lower_bound=pd.Series(lower, index=future_idx, name="yhat_lower"),
            upper_bound=pd.Series(upper, index=future_idx, name="yhat_upper"),
        )
