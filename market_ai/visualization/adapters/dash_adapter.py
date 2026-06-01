"""Visualization adapter wrapping ``dash`` (optional).

Dash is a production web-app framework built on top of Plotly.  This adapter
returns a ``dash.Dash`` application object containing the requested chart as
the app layout.  Callers can call ``.run_server()`` or embed the returned app
in an existing Dash server.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from market_ai.visualization.adapters.base import OptionalVisualizationAdapter


class DashAdapter(OptionalVisualizationAdapter):
    engine_name = "dash"
    dependency_name = "dash"

    def candlestick(self, ohlcv: pd.DataFrame) -> Any:
        self.require_available()
        import dash  # type: ignore
        from dash import dcc, html  # type: ignore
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
        app = dash.Dash(__name__)
        app.layout = html.Div([dcc.Graph(figure=fig)])
        return app

    def line(self, series: pd.Series, title: str = "") -> Any:
        self.require_available()
        import dash  # type: ignore
        from dash import dcc, html  # type: ignore
        import plotly.express as px  # type: ignore

        fig = px.line(series, title=title)
        app = dash.Dash(__name__)
        app.layout = html.Div([dcc.Graph(figure=fig)])
        return app

    def bar(self, series: pd.Series, title: str = "") -> Any:
        self.require_available()
        import dash  # type: ignore
        from dash import dcc, html  # type: ignore
        import plotly.express as px  # type: ignore

        fig = px.bar(series, title=title)
        app = dash.Dash(__name__)
        app.layout = html.Div([dcc.Graph(figure=fig)])
        return app
