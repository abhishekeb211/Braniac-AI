"""Visualization backend registry.

Priority order: plotly > bokeh > dash > streamlit > panel.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from market_ai.visualization.adapters.base import (
    EngineAvailability,
    OptionalVisualizationAdapter,
    VisualizationAdapter,
)
from market_ai.visualization.adapters.bokeh_adapter import BokehAdapter
from market_ai.visualization.adapters.dash_adapter import DashAdapter
from market_ai.visualization.adapters.panel_adapter import PanelAdapter
from market_ai.visualization.adapters.plotly_adapter import PlotlyAdapter
from market_ai.visualization.adapters.streamlit_adapter import StreamlitAdapter

_registry_singleton: Optional["VisualizationRegistry"] = None


class VisualizationRegistry:
    """Priority-ordered registry of visualization backend adapters."""

    def __init__(self, adapters: Sequence[OptionalVisualizationAdapter]) -> None:
        self._adapters: Dict[str, OptionalVisualizationAdapter] = {
            a.engine_name: a for a in adapters
        }
        self._priority: List[str] = [a.engine_name for a in adapters]

    def resolve(self, engine_name: Optional[str] = None) -> VisualizationAdapter:
        if engine_name is not None:
            if engine_name not in self._adapters:
                raise RuntimeError(
                    f"Unknown visualization backend '{engine_name}'. "
                    f"Registered: {list(self._adapters.keys())}"
                )
            adapter = self._adapters[engine_name]
            adapter.require_available()
            return adapter  # type: ignore[return-value]

        for name in self._priority:
            adapter = self._adapters[name]
            if adapter.is_available():
                return adapter  # type: ignore[return-value]

        raise ValueError(
            "No visualization backend is available. "
            "Install one of: plotly, bokeh, dash, streamlit, panel."
        )

    def availability_report(self) -> List[EngineAvailability]:
        return [self._adapters[name].availability() for name in self._priority]


def get_default_registry() -> VisualizationRegistry:
    """Module-level singleton: plotly > bokeh > dash > streamlit > panel."""
    global _registry_singleton
    if _registry_singleton is None:
        _registry_singleton = VisualizationRegistry(
            [
                PlotlyAdapter(),
                BokehAdapter(),
                DashAdapter(),
                StreamlitAdapter(),
                PanelAdapter(),
            ]
        )
    return _registry_singleton
