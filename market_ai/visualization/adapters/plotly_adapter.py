"""Visualization adapter wrapping ``plotly`` (optional)."""

from __future__ import annotations

from typing import Any

import pandas as pd

from market_ai.visualization.adapters.base import OptionalVisualizationAdapter


class PlotlyAdapter(OptionalVisualizationAdapter):
    engine_name = "plotly"
    dependency_name = "plotly"

    def candlestick(self, ohlcv: pd.DataFrame) -> Any:
        self.require_available()
        import plotly.graph_objects as go  # type: ignore

        fig = go.Figure(
            data=go.Candlestick(
                x=ohlcv.index,
                open=ohlcv["open"],
                high=ohlcv["high"],
                low=ohlcv["low"],
                close=ohlcv["close"],
            )
        )
        return fig

    def line(self, series: pd.Series, title: str = "") -> Any:
        self.require_available()
        import plotly.express as px  # type: ignore

        return px.line(series, title=title)

    def bar(self, series: pd.Series, title: str = "") -> Any:
        self.require_available()
        import plotly.express as px  # type: ignore

        return px.bar(series, title=title)
