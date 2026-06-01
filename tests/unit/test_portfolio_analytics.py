"""
Tests for market_ai.portfolio.analytics — pure-Python stat computation.
"""

from __future__ import annotations

import math
from market_ai.portfolio.analytics import compute_analytics, AnalyticsResult


def test_empty_returns_zero_analytics():
    r = compute_analytics([])
    assert r.trade_count == 0
    assert r.win_rate == 0.0
    assert r.sharpe_ratio is None
    assert r.sortino_ratio is None
    assert r.max_drawdown == 0.0
    assert r.total_pnl == 0.0


def test_all_wins():
    r = compute_analytics([10.0, 20.0, 15.0])
    assert r.win_count == 3
    assert r.loss_count == 0
    assert r.win_rate == 1.0
    assert r.total_pnl == 45.0
    assert r.profit_factor == 0.0  # no losses → 0 by convention
    assert r.avg_loss_pnl == 0.0
    assert r.max_drawdown == 0.0


def test_all_losses():
    r = compute_analytics([-5.0, -10.0, -15.0])
    assert r.win_count == 0
    assert r.loss_count == 3
    assert r.win_rate == 0.0
    assert r.avg_win_pnl == 0.0
    assert r.total_pnl == pytest.approx(-30.0)
    assert r.profit_factor == 0.0


def test_mixed_win_rate():
    r = compute_analytics([10.0, -5.0, 20.0, -15.0])
    assert r.trade_count == 4
    assert r.win_count == 2
    assert r.loss_count == 2
    assert r.win_rate == pytest.approx(0.5)
    assert r.avg_win_pnl == pytest.approx(15.0)
    assert r.avg_loss_pnl == pytest.approx(-10.0)
    assert r.total_pnl == pytest.approx(10.0)


def test_profit_factor():
    r = compute_analytics([10.0, -5.0, 20.0, -15.0])
    # gross_wins=30, gross_losses=20 → 1.5
    assert r.profit_factor == pytest.approx(1.5)


def test_max_drawdown_simple():
    # peak=30, trough=10 → dd=20
    r = compute_analytics([10.0, 20.0, -20.0, 0.0])
    assert r.max_drawdown == pytest.approx(20.0)


def test_max_drawdown_monotone_up():
    r = compute_analytics([5.0, 10.0, 15.0])
    assert r.max_drawdown == 0.0


def test_max_drawdown_monotone_down():
    r = compute_analytics([-5.0, -10.0])
    # no peak above zero; drawdown tracks from 0 → -5 → -15; peak stays 0
    assert r.max_drawdown == pytest.approx(15.0)


def test_sharpe_ratio_positive_for_all_wins():
    r = compute_analytics([10.0, 12.0, 11.0])
    assert r.sharpe_ratio is not None
    assert r.sharpe_ratio > 0.0


def test_sharpe_none_when_all_identical():
    # stdev == 0 → sharpe must be None
    r = compute_analytics([5.0, 5.0, 5.0])
    assert r.sharpe_ratio is None


def test_sortino_none_when_no_losses():
    r = compute_analytics([5.0, 10.0])
    # no downside deviations → downside_dev == 0 → None
    assert r.sortino_ratio is None


def test_sortino_positive_when_mostly_wins():
    r = compute_analytics([10.0, 10.0, -1.0])
    assert r.sortino_ratio is not None
    assert r.sortino_ratio > 0.0


def test_analytics_result_dataclass_fields():
    r = AnalyticsResult()
    assert hasattr(r, "trade_count")
    assert hasattr(r, "sharpe_ratio")
    assert hasattr(r, "max_drawdown")
    assert r.pnl_series == []


import pytest  # noqa: E402 — must come after all functions that use it
