"""market_ai.visualization.adapters — optional visualization backend adapters."""

from market_ai.visualization.adapters.base import (
    EngineAvailability,
    OptionalVisualizationAdapter,
    VisualizationAdapter,
)
from market_ai.visualization.adapters.bokeh_adapter import BokehAdapter
from market_ai.visualization.adapters.dash_adapter import DashAdapter
from market_ai.visualization.adapters.panel_adapter import PanelAdapter
from market_ai.visualization.adapters.plotly_adapter import PlotlyAdapter
from market_ai.visualization.adapters.registry import (
    VisualizationRegistry,
    get_default_registry,
)
from market_ai.visualization.adapters.streamlit_adapter import StreamlitAdapter

__all__ = [
    "EngineAvailability",
    "VisualizationAdapter",
    "OptionalVisualizationAdapter",
    "PlotlyAdapter",
    "BokehAdapter",
    "DashAdapter",
    "StreamlitAdapter",
    "PanelAdapter",
    "VisualizationRegistry",
    "get_default_registry",
]
