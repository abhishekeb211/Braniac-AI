"""Visualization adapter wrapping ``streamlit`` (optional).

Streamlit renders charts by calling its own rendering functions at script
execution time.  This adapter is intentionally thin: each method returns a
``dict`` descriptor (engine, chart_type, data) rather than a live Streamlit
widget, because Streamlit charts cannot be constructed outside of an active
script context.

To actually render, call the adapter inside a Streamlit script:

    import streamlit as st
    adapter = StreamlitAdapter()
    descriptor = adapter.line(series, title="Close Price")
    # Then inside your Streamlit script:
    st.line_chart(descriptor["data"])
"""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd

from market_ai.visualization.adapters.base import OptionalVisualizationAdapter


class StreamlitAdapter(OptionalVisualizationAdapter):
    engine_name = "streamlit"
    dependency_name = "streamlit"

    def candlestick(self, ohlcv: pd.DataFrame) -> Dict[str, Any]:
        self.require_available()
        return {
            "engine": self.engine_name,
            "chart_type": "candlestick",
            "data": ohlcv[["open", "high", "low", "close"]],
            "note": "Use st.line_chart(data) or a plotly figure inside a Streamlit script.",
        }

    def line(self, series: pd.Series, title: str = "") -> Dict[str, Any]:
        self.require_available()
        return {
            "engine": self.engine_name,
            "chart_type": "line",
            "data": series,
            "title": title,
        }

    def bar(self, series: pd.Series, title: str = "") -> Dict[str, Any]:
        self.require_available()
        return {
            "engine": self.engine_name,
            "chart_type": "bar",
            "data": series,
            "title": title,
        }
