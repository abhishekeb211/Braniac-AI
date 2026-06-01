"""Unit tests for the backtesting engine adapter contract.

Mirrors tests/unit/ta/test_ta_engine_contract.py — verifies:
- Adapters report unavailable and raise RuntimeError when the dependency is missing.
- Adapters report available when the dependency is present.
- Registry resolves the highest-priority available engine.
- Registry raises ValueError when no engine is available.
- Registry raises RuntimeError for an unknown engine name.
- Registry raises RuntimeError for an unavailable named engine.
- Availability report lists all registered engines.
"""

from __future__ import annotations

import pytest

from market_ai.backtesting.adapters.base import EngineAvailability
from market_ai.backtesting.adapters.backtesting_py_adapter import BacktestingPyAdapter
from market_ai.backtesting.adapters.backtrader_adapter import BacktraderAdapter
from market_ai.backtesting.adapters.bt_adapter import BtAdapter
from market_ai.backtesting.adapters.registry import BacktestEngineRegistry
from market_ai.backtesting.adapters.vectorbt_adapter import VectorbtAdapter

# ── Adapter fail-closed behaviour ─────────────────────────────────────────────


def test_backtest_adapters_fail_closed_when_dependency_missing(monkeypatch):
    """All adapters must report unavailable and raise when find_spec returns None."""
    monkeypatch.setattr(
        "market_ai.backtesting.adapters.base.importlib.util.find_spec",
        lambda _dep: None,
    )

    adapters = [
        VectorbtAdapter(),
        BacktraderAdapter(),
        BacktestingPyAdapter(),
        BtAdapter(),
    ]
    for adapter in adapters:
        avail = adapter.availability()
        assert isinstance(avail, EngineAvailability)
        assert avail.available is False
        assert avail.dependency in avail.reason

        with pytest.raises(RuntimeError, match="not available"):
            adapter.require_available()


def test_backtest_adapters_report_available_when_dependency_present(monkeypatch):
    """Adapters must report available when their package is findable."""

    known_deps = {"vectorbt", "backtrader", "backtesting", "bt"}

    def fake_find_spec(dep: str):
        return object() if dep in known_deps else None

    monkeypatch.setattr(
        "market_ai.backtesting.adapters.base.importlib.util.find_spec",
        fake_find_spec,
    )

    for adapter in [VectorbtAdapter(), BacktraderAdapter(), BacktestingPyAdapter(), BtAdapter()]:
        assert adapter.is_available() is True
        assert adapter.availability().available is True


# ── Registry resolution ───────────────────────────────────────────────────────


def test_registry_resolves_highest_priority_available_engine(monkeypatch):
    """Registry must return the first adapter in priority order that is available."""

    def find_spec_only_bt(dep: str):
        return object() if dep == "bt" else None

    monkeypatch.setattr(
        "market_ai.backtesting.adapters.base.importlib.util.find_spec",
        find_spec_only_bt,
    )

    registry = BacktestEngineRegistry([
        VectorbtAdapter(),
        BacktraderAdapter(),
        BacktestingPyAdapter(),
        BtAdapter(),
    ])
    engine = registry.resolve()
    assert engine.engine_name == "bt"


def test_registry_raises_when_no_engine_available(monkeypatch):
    """Registry must raise ValueError when no adapter is available."""
    monkeypatch.setattr(
        "market_ai.backtesting.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )

    registry = BacktestEngineRegistry([
        VectorbtAdapter(),
        BacktraderAdapter(),
        BacktestingPyAdapter(),
        BtAdapter(),
    ])
    with pytest.raises(ValueError, match="No backtesting engine is available"):
        registry.resolve()


def test_registry_raises_on_unknown_engine_name(monkeypatch):
    """Registry must raise RuntimeError for engine names that are not registered."""
    monkeypatch.setattr(
        "market_ai.backtesting.adapters.base.importlib.util.find_spec",
        lambda _: object(),
    )
    registry = BacktestEngineRegistry([VectorbtAdapter(), BacktraderAdapter()])
    with pytest.raises(RuntimeError, match="Unknown backtesting engine"):
        registry.resolve("nonexistent_engine")


def test_registry_raises_on_unavailable_named_engine(monkeypatch):
    """Registry must raise RuntimeError when a named engine is registered but unavailable."""
    monkeypatch.setattr(
        "market_ai.backtesting.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = BacktestEngineRegistry([VectorbtAdapter(), BacktraderAdapter()])
    with pytest.raises(RuntimeError, match="not available"):
        registry.resolve("vectorbt")


def test_registry_availability_report_lists_all_engines(monkeypatch):
    """availability_report() must return an entry for every registered adapter."""
    monkeypatch.setattr(
        "market_ai.backtesting.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = BacktestEngineRegistry([
        VectorbtAdapter(),
        BacktraderAdapter(),
        BacktestingPyAdapter(),
        BtAdapter(),
    ])
    report = registry.availability_report()
    assert len(report) == 4
    names = {r.name for r in report}
    assert names == {"vectorbt", "backtrader", "backtesting_py", "bt"}
    for entry in report:
        assert isinstance(entry, EngineAvailability)
        assert entry.available is False
