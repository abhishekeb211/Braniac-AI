"""Contract tests for ML research engine adapters (Phase 50 Slice 2)."""

from __future__ import annotations

import pytest

from market_ai.research.adapters.base import EngineAvailability
from market_ai.research.adapters.mlfinlab_adapter import MlfinlabAdapter
from market_ai.research.adapters.pycaret_adapter import PyCaretAdapter
from market_ai.research.adapters.registry import ResearchEngineRegistry

_ADAPTERS = [MlfinlabAdapter(), PyCaretAdapter()]


def test_research_adapters_fail_closed(monkeypatch):
    monkeypatch.setattr(
        "market_ai.research.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    for adapter in _ADAPTERS:
        avail = adapter.availability()
        assert isinstance(avail, EngineAvailability)
        assert avail.available is False
        assert avail.dependency in avail.reason
        with pytest.raises(RuntimeError, match="not available"):
            adapter.require_available()


def test_research_adapters_available_when_dep_present(monkeypatch):
    monkeypatch.setattr(
        "market_ai.research.adapters.base.importlib.util.find_spec",
        lambda _: object(),
    )
    for adapter in _ADAPTERS:
        assert adapter.is_available() is True


def test_research_registry_resolves_first_available(monkeypatch):
    monkeypatch.setattr(
        "market_ai.research.adapters.base.importlib.util.find_spec",
        lambda dep: object() if dep == "pycaret" else None,
    )
    registry = ResearchEngineRegistry([MlfinlabAdapter(), PyCaretAdapter()])
    engine = registry.resolve()
    assert engine.engine_name == "pycaret"


def test_research_registry_raises_when_none_available(monkeypatch):
    monkeypatch.setattr(
        "market_ai.research.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = ResearchEngineRegistry([MlfinlabAdapter(), PyCaretAdapter()])
    with pytest.raises(ValueError, match="No ML research engine"):
        registry.resolve()


def test_research_registry_raises_on_unknown_engine(monkeypatch):
    monkeypatch.setattr(
        "market_ai.research.adapters.base.importlib.util.find_spec",
        lambda _: object(),
    )
    registry = ResearchEngineRegistry([MlfinlabAdapter()])
    with pytest.raises(RuntimeError, match="Unknown research engine"):
        registry.resolve("nonexistent")


def test_research_registry_raises_on_unavailable_named(monkeypatch):
    monkeypatch.setattr(
        "market_ai.research.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = ResearchEngineRegistry([MlfinlabAdapter()])
    with pytest.raises(RuntimeError, match="not available"):
        registry.resolve("mlfinlab")


def test_research_registry_availability_report(monkeypatch):
    monkeypatch.setattr(
        "market_ai.research.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = ResearchEngineRegistry([MlfinlabAdapter(), PyCaretAdapter()])
    report = registry.availability_report()
    assert len(report) == 2
    assert {r.name for r in report} == {"mlfinlab", "pycaret"}
    for entry in report:
        assert entry.available is False
