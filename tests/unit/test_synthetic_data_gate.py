"""
Unit tests for market_ai/data/training_store.py — synthetic data gate.

Verifies that _generate_fallback_data():
  - Raises RuntimeError when USE_SYNTHETIC_DATA is False (default)
  - Runs and returns data when USE_SYNTHETIC_DATA is True
  - Emits a WARNING log when synthetic data is generated
"""
from __future__ import annotations

import logging
import pytest
from unittest import mock


def _get_store():
    """Return a TrainingDataStore instance (bypasses lru_cache on settings)."""
    from market_ai.data.training_store import TrainingDataStore
    return TrainingDataStore()


# ── Flag=False (default) ──────────────────────────────────────────────────────

def test_fallback_raises_when_synthetic_disabled():
    """RuntimeError raised when use_synthetic_data is False."""
    store = _get_store()

    mock_settings = mock.MagicMock()
    mock_settings.use_synthetic_data = False

    with mock.patch("config.settings.get_settings", return_value=mock_settings):
        with pytest.raises(RuntimeError, match="USE_SYNTHETIC_DATA"):
            store._generate_fallback_data("AAPL", "1d", 30)


def test_fallback_raises_for_any_symbol_when_disabled():
    """Gate applies to all symbols, not just AAPL."""
    store = _get_store()

    mock_settings = mock.MagicMock()
    mock_settings.use_synthetic_data = False

    with mock.patch("config.settings.get_settings", return_value=mock_settings):
        with pytest.raises(RuntimeError):
            store._generate_fallback_data("BTC-USD", "1h", 7)


# ── Flag=True ─────────────────────────────────────────────────────────────────

def test_fallback_runs_when_synthetic_enabled():
    """Returns a positive row count when use_synthetic_data is True."""
    store = _get_store()

    mock_settings = mock.MagicMock()
    mock_settings.use_synthetic_data = True

    with mock.patch("config.settings.get_settings", return_value=mock_settings):
        with mock.patch.object(store, "save_data", return_value=10):
            result = store._generate_fallback_data("AAPL", "1d", 30)
    assert isinstance(result, int)
    assert result >= 0


# ── Warning log ───────────────────────────────────────────────────────────────

def test_fallback_emits_warning_when_running(caplog):
    """Logger must emit a WARNING-level message when synthetic data runs."""
    store = _get_store()

    mock_settings = mock.MagicMock()
    mock_settings.use_synthetic_data = True

    with mock.patch("config.settings.get_settings", return_value=mock_settings):
        with mock.patch.object(store, "save_data", return_value=0):
            with caplog.at_level(logging.WARNING, logger="training_store"):
                store._generate_fallback_data("AAPL", "1d", 10)

    warning_msgs = [r.message for r in caplog.records if r.levelno >= logging.WARNING]
    assert any("synthetic" in m.lower() or "seeded" in m.lower() for m in warning_msgs), (
        f"Expected synthetic data WARNING, got: {warning_msgs}"
    )
