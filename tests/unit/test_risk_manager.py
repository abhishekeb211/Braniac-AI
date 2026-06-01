"""
Unit tests for market_ai/risk/risk_manager.py

Covers:
  - PASS / WARN / REJECT for each asset type
  - Stale data rejection
  - Ensemble disagreement warning (US equity)
  - BSE/NSE mismatch rejection (India equity)
  - NIFTY direction conflict warning
  - Crypto: wide spread (WARN + REJECT) and volume collapse
  - Index: stale data only
  - Clean signal pass-through
"""
from __future__ import annotations

import pytest
from datetime import datetime, timezone, timedelta

from market_ai.risk.risk_manager import (
    RiskManager,
    RiskInput,
    RiskResult,
    ActionClass,
)

rm = RiskManager()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _inp(**kwargs) -> RiskInput:
    """Build a minimal RiskInput; defaults give a clean US equity signal."""
    defaults = dict(
        internal_symbol="AAPL",
        asset_type="equity_us",
        direction_prob=0.70,
        confidence=0.80,
        last_bar_time=_now() - timedelta(hours=1),
    )
    defaults.update(kwargs)
    return RiskInput(**defaults)


# ── Universal: stale data ─────────────────────────────────────────────────────

def test_stale_data_rejects_us_equity():
    inp = _inp(last_bar_time=_now() - timedelta(hours=30))
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.REJECT
    assert any("stale_data" in f for f in result.risk_flags)


def test_stale_data_rejects_crypto_at_2h():
    inp = _inp(asset_type="crypto", last_bar_time=_now() - timedelta(hours=3))
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.REJECT


def test_stale_data_rejects_index():
    inp = _inp(asset_type="index", last_bar_time=_now() - timedelta(hours=30))
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.REJECT


def test_no_last_bar_time_skips_staleness_check():
    inp = _inp(last_bar_time=None)
    result = rm.evaluate(inp)
    # Should PASS with clean inputs
    assert result.action_class == ActionClass.PASS


# ── Universal: low confidence ─────────────────────────────────────────────────

def test_low_confidence_rejects():
    inp = _inp(confidence=0.10)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.REJECT
    assert any("low_confidence" in f for f in result.risk_flags)


def test_marginal_confidence_warns():
    inp = _inp(confidence=0.30)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.WARN
    assert any("marginal_confidence" in f for f in result.risk_flags)


# ── US Equity: ensemble disagreement ─────────────────────────────────────────

def test_us_equity_ensemble_disagreement_warns():
    inp = _inp(lgbm_prob=0.80, catboost_prob=0.40)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.WARN
    assert any("ensemble_disagreement" in f for f in result.risk_flags)


def test_us_equity_ensemble_agreement_passes():
    inp = _inp(lgbm_prob=0.70, catboost_prob=0.72)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.PASS
    assert not any("ensemble_disagreement" in f for f in result.risk_flags)


# ── India Equity: BSE/NSE mismatch ───────────────────────────────────────────

def test_india_equity_bse_nse_mismatch_rejects():
    inp = _inp(asset_type="equity_india", bse_nse_mismatch=True)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.REJECT
    assert any("bse_nse" in f for f in result.risk_flags)


def test_india_equity_nifty_conflict_warns():
    # Model says UP (0.70 > 0.5 → direction +1), NIFTY says DOWN (-1)
    inp = _inp(asset_type="equity_india", direction_prob=0.70, nifty_direction=-1)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.WARN
    assert any("nifty_direction_conflict" in f for f in result.risk_flags)


def test_india_equity_nifty_no_conflict_passes():
    # Model says UP (0.70), NIFTY says UP (+1) → no conflict
    inp = _inp(asset_type="equity_india", direction_prob=0.70, nifty_direction=1)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.PASS


# ── Crypto: spread ────────────────────────────────────────────────────────────

def test_crypto_wide_spread_rejects():
    inp = _inp(asset_type="crypto", spread_pct=3.5)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.REJECT
    assert any("reject:wide_spread" in f for f in result.risk_flags)


def test_crypto_moderate_spread_warns():
    inp = _inp(asset_type="crypto", spread_pct=1.0)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.WARN
    assert any("wide_spread" in f for f in result.risk_flags)


def test_crypto_tight_spread_passes():
    inp = _inp(asset_type="crypto", spread_pct=0.1)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.PASS


# ── Crypto: volume collapse ───────────────────────────────────────────────────

def test_crypto_volume_collapse_warns():
    inp = _inp(asset_type="crypto", volume_z_score=-3.0)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.WARN
    assert any("volume_collapse_z" in f for f in result.risk_flags)


# ── Signal derivation ─────────────────────────────────────────────────────────

def test_clean_signal_gets_buy_above_060():
    inp = _inp(direction_prob=0.65)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.PASS
    assert result.signal == "BUY"


def test_clean_signal_gets_sell_below_040():
    inp = _inp(direction_prob=0.30)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.PASS
    assert result.signal == "SELL"


def test_clean_signal_gets_hold_between():
    inp = _inp(direction_prob=0.50)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.PASS
    assert result.signal == "HOLD"


# ── Rejection sets signal to None ────────────────────────────────────────────

def test_rejected_signal_is_none():
    inp = _inp(confidence=0.05)
    result = rm.evaluate(inp)
    assert result.action_class == ActionClass.REJECT
    assert result.signal is None
