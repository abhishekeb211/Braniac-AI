"""Contract tests for forecasting and feature-extraction adapters (Phase 50 Slice 1)."""

from __future__ import annotations

import pytest

from market_ai.forecasting.adapters.base import EngineAvailability
from market_ai.forecasting.adapters.statsmodels_adapter import StatsmodelsAdapter
from market_ai.forecasting.adapters.prophet_adapter import ProphetAdapter
from market_ai.forecasting.adapters.tsfresh_adapter import TsfreshAdapter
from market_ai.forecasting.adapters.registry import (
    ForecastEngineRegistry,
    FeatureExtractionRegistry,
)

_FORECAST_ADAPTERS = [StatsmodelsAdapter(), ProphetAdapter()]
_FEATURE_ADAPTERS = [TsfreshAdapter()]


# ── Fail-closed ───────────────────────────────────────────────────────────────


def test_forecast_adapters_fail_closed(monkeypatch):
    monkeypatch.setattr(
        "market_ai.forecasting.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    for adapter in _FORECAST_ADAPTERS:
        avail = adapter.availability()
        assert isinstance(avail, EngineAvailability)
        assert avail.available is False
        assert avail.dependency in avail.reason
        with pytest.raises(RuntimeError, match="not available"):
            adapter.require_available()


def test_feature_adapters_fail_closed(monkeypatch):
    monkeypatch.setattr(
        "market_ai.forecasting.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    for adapter in _FEATURE_ADAPTERS:
        assert adapter.is_available() is False
        with pytest.raises(RuntimeError, match="not available"):
            adapter.require_available()


# ── Available when dep present ────────────────────────────────────────────────


def test_forecast_adapters_available_when_dep_present(monkeypatch):
    known = {"statsmodels", "prophet"}
    monkeypatch.setattr(
        "market_ai.forecasting.adapters.base.importlib.util.find_spec",
        lambda dep: object() if dep in known else None,
    )
    for adapter in _FORECAST_ADAPTERS:
        assert adapter.is_available() is True


def test_feature_adapters_available_when_dep_present(monkeypatch):
    monkeypatch.setattr(
        "market_ai.forecasting.adapters.base.importlib.util.find_spec",
        lambda _: object(),
    )
    for adapter in _FEATURE_ADAPTERS:
        assert adapter.is_available() is True


# ── Forecast registry ─────────────────────────────────────────────────────────


def test_forecast_registry_resolves_first_available(monkeypatch):
    monkeypatch.setattr(
        "market_ai.forecasting.adapters.base.importlib.util.find_spec",
        lambda dep: object() if dep == "prophet" else None,
    )
    registry = ForecastEngineRegistry([StatsmodelsAdapter(), ProphetAdapter()])
    engine = registry.resolve()
    assert engine.engine_name == "prophet"


def test_forecast_registry_raises_when_none_available(monkeypatch):
    monkeypatch.setattr(
        "market_ai.forecasting.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = ForecastEngineRegistry([StatsmodelsAdapter(), ProphetAdapter()])
    with pytest.raises(ValueError, match="No forecast engine"):
        registry.resolve()


def test_forecast_registry_raises_on_unknown_engine(monkeypatch):
    monkeypatch.setattr(
        "market_ai.forecasting.adapters.base.importlib.util.find_spec",
        lambda _: object(),
    )
    registry = ForecastEngineRegistry([StatsmodelsAdapter()])
    with pytest.raises(RuntimeError, match="Unknown forecast engine"):
        registry.resolve("nonexistent")


def test_forecast_registry_raises_on_unavailable_named(monkeypatch):
    monkeypatch.setattr(
        "market_ai.forecasting.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = ForecastEngineRegistry([StatsmodelsAdapter()])
    with pytest.raises(RuntimeError, match="not available"):
        registry.resolve("statsmodels")


def test_forecast_registry_availability_report(monkeypatch):
    monkeypatch.setattr(
        "market_ai.forecasting.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = ForecastEngineRegistry([StatsmodelsAdapter(), ProphetAdapter()])
    report = registry.availability_report()
    assert len(report) == 2
    assert {r.name for r in report} == {"statsmodels", "prophet"}


# ── Feature registry ──────────────────────────────────────────────────────────


def test_feature_registry_raises_when_none_available(monkeypatch):
    monkeypatch.setattr(
        "market_ai.forecasting.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = FeatureExtractionRegistry([TsfreshAdapter()])
    with pytest.raises(ValueError, match="No feature-extraction"):
        registry.resolve()


def test_feature_registry_availability_report(monkeypatch):
    monkeypatch.setattr(
        "market_ai.forecasting.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = FeatureExtractionRegistry([TsfreshAdapter()])
    report = registry.availability_report()
    assert len(report) == 1
    assert report[0].name == "tsfresh"
    assert report[0].available is False
