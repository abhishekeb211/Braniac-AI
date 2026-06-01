"""Visualization adapter wrapping ``panel`` (optional).

``panel`` is a composable analytical app layout library (HoloViz stack).
This adapter returns ``panel`` pane objects that can be embedded in Panel
dashboards or served via ``panel.serve()``.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from market_ai.visualization.adapters.base import OptionalVisualizationAdapter


class PanelAdapter(OptionalVisualizationAdapter):
    engine_name = "panel"
    dependency_name = "panel"

    def candlestick(self, ohlcv: pd.DataFrame) -> Any:
        self.require_available()
        import panel as pn  # type: ignore
        import plotly.graph_objects as go  # type: ignore

        pn.extension("plotly")
        fig = go.Figure(
            data=go.Candlestick(
                x=ohlcv.index,
                open=ohlcv["open"],
                high=ohlcv["high"],
                low=ohlcv["low"],
                close=ohlcv["close"],
            )
        )
        return pn.pane.Plotly(fig)

    def line(self, series: pd.Series, title: str = "") -> Any:
        self.require_available()
        import panel as pn  # type: ignore
        import plotly.express as px  # type: ignore

        pn.extension("plotly")
        fig = px.line(series, title=title)
        return pn.pane.Plotly(fig)

    def bar(self, series: pd.Series, title: str = "") -> Any:
        self.require_available()
        import panel as pn  # type: ignore
        import plotly.express as px  # type: ignore

        pn.extension("plotly")
        fig = px.bar(series, title=title)
        return pn.pane.Plotly(fig)
