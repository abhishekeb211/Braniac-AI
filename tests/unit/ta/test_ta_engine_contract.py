"""Unit tests for the TA engine adapter contract.

Mirrors tests/unit/storage/test_adapter_contract.py — verifies:
- Adapters report unavailable and raise RuntimeError when the dependency is missing.
- Registry resolves the highest-priority available engine.
- Registry raises when an unknown or unavailable engine name is requested.
- Availability report lists all registered engines.
"""

from __future__ import annotations

import pytest

from market_ai.ta.adapters.base import EngineAvailability
from market_ai.ta.adapters.pandas_ta_classic_adapter import PandasTAClassicAdapter
from market_ai.ta.adapters.pandas_ta_adapter import PandasTAAdapter
from market_ai.ta.adapters.talib_adapter import TALibAdapter
from market_ai.ta.registry import TAEngineRegistry


# ── Adapter fail-closed behaviour ─────────────────────────────────────────────


def test_ta_adapters_fail_closed_when_dependency_missing(monkeypatch):
    """All adapters must be unavailable and raise when find_spec returns None."""
    monkeypatch.setattr(
        "market_ai.ta.adapters.base.importlib.util.find_spec",
        lambda _dep: None,
    )

    adapters = [PandasTAClassicAdapter(), PandasTAAdapter(), TALibAdapter()]
    for adapter in adapters:
        avail = adapter.availability()
        assert isinstance(avail, EngineAvailability)
        assert avail.available is False
        assert avail.dependency in avail.reason

        with pytest.raises(RuntimeError, match="not available"):
            adapter.require_available()


def test_ta_adapters_report_available_when_dependency_present(monkeypatch):
    """Adapters must report available when their package is findable."""

    def fake_find_spec(dep: str):
        if dep in {"pandas_ta_classic", "pandas_ta", "talib"}:
            return object()
        return None

    monkeypatch.setattr(
        "market_ai.ta.adapters.base.importlib.util.find_spec",
        fake_find_spec,
    )

    for adapter in [PandasTAClassicAdapter(), PandasTAAdapter(), TALibAdapter()]:
        assert adapter.is_available() is True
        assert adapter.availability().available is True


# ── Registry resolution ───────────────────────────────────────────────────────


def test_registry_resolves_highest_priority_available_engine(monkeypatch):
    """Registry must return the first engine in priority order that is available."""

    def find_spec_only_classic(dep: str):
        return object() if dep == "pandas_ta_classic" else None

    monkeypatch.setattr(
        "market_ai.ta.adapters.base.importlib.util.find_spec",
        find_spec_only_classic,
    )

    registry = TAEngineRegistry([
        TALibAdapter(),
        PandasTAAdapter(),
        PandasTAClassicAdapter(),
    ])
    engine = registry.resolve()
    assert engine.engine_name == "pandas_ta_classic"


def test_registry_raises_when_no_engine_available(monkeypatch):
    """Registry must raise ValueError when all adapters are unavailable."""
    monkeypatch.setattr(
        "market_ai.ta.adapters.base.importlib.util.find_spec",
        lambda _dep: None,
    )

    registry = TAEngineRegistry([TALibAdapter(), PandasTAClassicAdapter()])
    with pytest.raises(ValueError, match="No TA engine adapter is available"):
        registry.resolve()


def test_registry_raises_on_unknown_engine_name():
    """Requesting an unregistered engine name must raise RuntimeError."""
    registry = TAEngineRegistry([PandasTAClassicAdapter()])
    with pytest.raises(RuntimeError, match="not registered"):
        registry.resolve("nonexistent_engine")


def test_registry_raises_on_unavailable_named_engine(monkeypatch):
    """Requesting a registered but unavailable engine must raise RuntimeError."""
    monkeypatch.setattr(
        "market_ai.ta.adapters.base.importlib.util.find_spec",
        lambda _dep: None,
    )

    registry = TAEngineRegistry([TALibAdapter()])
    with pytest.raises(RuntimeError, match="not available"):
        registry.resolve("talib")


def test_registry_availability_report_lists_all_engines(monkeypatch):
    """availability_report() must include an entry for every registered engine."""

    def fake_find_spec(dep: str):
        return object() if dep == "pandas_ta_classic" else None

    monkeypatch.setattr(
        "market_ai.ta.adapters.base.importlib.util.find_spec",
        fake_find_spec,
    )

    registry = TAEngineRegistry([
        TALibAdapter(),
        PandasTAAdapter(),
        PandasTAClassicAdapter(),
    ])
    report = registry.availability_report()
    assert len(report) == 3
    names = {r["engine"] for r in report}
    assert names == {"talib", "pandas_ta", "pandas_ta_classic"}
    # only classic should be available
    available_names = {r["engine"] for r in report if r["available"]}
    assert available_names == {"pandas_ta_classic"}
