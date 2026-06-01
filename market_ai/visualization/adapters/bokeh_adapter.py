"""Visualization adapter wrapping ``bokeh`` (optional)."""

from __future__ import annotations

from typing import Any

import pandas as pd

from market_ai.visualization.adapters.base import OptionalVisualizationAdapter


class BokehAdapter(OptionalVisualizationAdapter):
    engine_name = "bokeh"
    dependency_name = "bokeh"

    def candlestick(self, ohlcv: pd.DataFrame) -> Any:
        self.require_available()
        from bokeh.plotting import figure  # type: ignore

        inc = ohlcv["close"] >= ohlcv["open"]
        dec = ~inc

        p = figure(x_axis_type="datetime", title="Candlestick", height=400, width=800)
        p.segment(ohlcv.index, ohlcv["high"], ohlcv.index, ohlcv["low"], color="black")

        width_ms = 12 * 60 * 60 * 1000  # 12-hour bar width in milliseconds
        p.vbar(ohlcv.index[inc], width_ms, ohlcv["open"][inc], ohlcv["close"][inc], fill_color="green", line_color="green")
        p.vbar(ohlcv.index[dec], width_ms, ohlcv["open"][dec], ohlcv["close"][dec], fill_color="red", line_color="red")
        return p

    def line(self, series: pd.Series, title: str = "") -> Any:
        self.require_available()
        from bokeh.plotting import figure  # type: ignore

        p = figure(x_axis_type="datetime", title=title, height=300, width=700)
        p.line(series.index, series.values, line_width=2)
        return p

    def bar(self, series: pd.Series, title: str = "") -> Any:
        self.require_available()
        from bokeh.plotting import figure  # type: ignore

        p = figure(x_range=[str(x) for x in series.index], title=title, height=300, width=700)
        p.vbar(x=[str(x) for x in series.index], top=series.values, width=0.9)
        return p
