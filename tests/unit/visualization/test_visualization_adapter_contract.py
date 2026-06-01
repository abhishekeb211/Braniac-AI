"""Contract tests for visualization backend adapters (Phase 50 Slice 3/4)."""

from __future__ import annotations

import pytest

from market_ai.visualization.adapters.base import EngineAvailability
from market_ai.visualization.adapters.bokeh_adapter import BokehAdapter
from market_ai.visualization.adapters.dash_adapter import DashAdapter
from market_ai.visualization.adapters.panel_adapter import PanelAdapter
from market_ai.visualization.adapters.plotly_adapter import PlotlyAdapter
from market_ai.visualization.adapters.registry import VisualizationRegistry
from market_ai.visualization.adapters.streamlit_adapter import StreamlitAdapter

_ADAPTERS = [
    PlotlyAdapter(),
    BokehAdapter(),
    DashAdapter(),
    StreamlitAdapter(),
    PanelAdapter(),
]


def test_visualization_adapters_fail_closed(monkeypatch):
    monkeypatch.setattr(
        "market_ai.visualization.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    for adapter in _ADAPTERS:
        avail = adapter.availability()
        assert isinstance(avail, EngineAvailability)
        assert avail.available is False
        assert avail.dependency in avail.reason
        with pytest.raises(RuntimeError, match="not available"):
            adapter.require_available()


def test_visualization_adapters_available_when_dep_present(monkeypatch):
    known = {"plotly", "bokeh", "dash", "streamlit", "panel"}
    monkeypatch.setattr(
        "market_ai.visualization.adapters.base.importlib.util.find_spec",
        lambda dep: object() if dep in known else None,
    )
    for adapter in _ADAPTERS:
        assert adapter.is_available() is True
        assert adapter.availability().available is True


def test_visualization_registry_resolves_first_available(monkeypatch):
    monkeypatch.setattr(
        "market_ai.visualization.adapters.base.importlib.util.find_spec",
        lambda dep: object() if dep == "streamlit" else None,
    )
    registry = VisualizationRegistry(
        [PlotlyAdapter(), BokehAdapter(), DashAdapter(), StreamlitAdapter(), PanelAdapter()]
    )
    engine = registry.resolve()
    assert engine.engine_name == "streamlit"


def test_visualization_registry_raises_when_none_available(monkeypatch):
    monkeypatch.setattr(
        "market_ai.visualization.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = VisualizationRegistry([PlotlyAdapter(), BokehAdapter()])
    with pytest.raises(ValueError, match="No visualization backend"):
        registry.resolve()


def test_visualization_registry_raises_on_unknown_engine(monkeypatch):
    monkeypatch.setattr(
        "market_ai.visualization.adapters.base.importlib.util.find_spec",
        lambda _: object(),
    )
    registry = VisualizationRegistry([PlotlyAdapter()])
    with pytest.raises(RuntimeError, match="Unknown visualization backend"):
        registry.resolve("nonexistent")


def test_visualization_registry_raises_on_unavailable_named(monkeypatch):
    monkeypatch.setattr(
        "market_ai.visualization.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = VisualizationRegistry([PlotlyAdapter()])
    with pytest.raises(RuntimeError, match="not available"):
        registry.resolve("plotly")


def test_visualization_registry_availability_report_lists_all(monkeypatch):
    monkeypatch.setattr(
        "market_ai.visualization.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = VisualizationRegistry(
        [PlotlyAdapter(), BokehAdapter(), DashAdapter(), StreamlitAdapter(), PanelAdapter()]
    )
    report = registry.availability_report()
    assert len(report) == 5
    names = {r.name for r in report}
    assert names == {"plotly", "bokeh", "dash", "streamlit", "panel"}
    for entry in report:
        assert isinstance(entry, EngineAvailability)
        assert entry.available is False
