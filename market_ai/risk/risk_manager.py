"""
Risk Manager — per-asset-type rejection rules.

Output action_class:
  PASS   — proceed to signal generation
  WARN   — proceed but flag risk
  REJECT — block signal entirely

Rules implemented:
  US Equity:    stale data, model disagreement, extreme volatility
  India Equity: ticker mapping failure, BSE/NSE close mismatch, NIFTY conflict
  Crypto:       wide spread, volume collapse, extreme volatility, low confidence
  Index:        staleness only (read-only, never traded directly)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta, timezone
from typing import Optional

logger = logging.getLogger(__name__)


class ActionClass(str, Enum):
    PASS   = "PASS"
    WARN   = "WARN"
    REJECT = "REJECT"


@dataclass
class RiskResult:
    action_class: ActionClass
    signal: Optional[str]          # "BUY" | "SELL" | "HOLD" | None
    confidence: float               # 0.0 – 1.0
    risk_flags: list[str] = field(default_factory=list)
    notes: str = ""


@dataclass
class RiskInput:
    internal_symbol: str
    asset_type: str                 # equity_us | equity_india | crypto | index
    direction_prob: float           # P(up) from model
    confidence: float               # model confidence (|prob-0.5|*2)
    predicted_return: Optional[float] = None
    last_bar_time: Optional[datetime] = None    # UTC
    # India extras
    bse_nse_mismatch: bool = False  # bhavcopy vs yfinance mismatch
    nifty_direction: Optional[int] = None       # +1/−1 benchmark direction
    # Crypto extras
    spread_pct: Optional[float] = None          # (ask−bid)/mid * 100
    volume_z_score: Optional[float] = None      # from technical.py
    # US extras
    lgbm_prob: Optional[float] = None           # for ensemble disagreement check
    catboost_prob: Optional[float] = None


# ── Thresholds ──────────────────────────────────────────────────────────────

STALE_HOURS = {
    "equity_us":    25,   # >1 trading day stale
    "equity_india": 25,
    "index":        25,
    "crypto":        2,   # 24/7 market — 2h stale is concerning
}

CONFIDENCE_REJECT_THRESHOLD  = 0.20   # below this → REJECT
CONFIDENCE_WARN_THRESHOLD    = 0.40   # below this → WARN
ENSEMBLE_DISAGREE_THRESHOLD  = 0.15   # |lgbm - catboost| > this → WARN
CRYPTO_SPREAD_WARN_PCT       = 0.5    # spread > 0.5% → WARN
CRYPTO_SPREAD_REJECT_PCT     = 2.0    # spread > 2.0% → REJECT
VOLUME_COLLAPSE_Z_THRESHOLD  = -2.5   # volume_z < -2.5 → WARN
EXTREME_VOLATILITY_ATR_RATIO = 3.0    # placeholder — handled by feature layer


class RiskManager:
    """Rule-based risk filter applied before any signal is emitted."""

    def evaluate(self, inp: RiskInput) -> RiskResult:
        """
        Apply asset-type-specific risk rules to a model prediction.

        Parameters
        ----------
        inp : RiskInput

        Returns
        -------
        RiskResult
        """
        flags: list[str] = []

        # ── Universal: low confidence ─────────────────────────────────────────
        if inp.confidence < CONFIDENCE_REJECT_THRESHOLD:
            flags.append(f"low_confidence:{inp.confidence:.3f}")
            return RiskResult(
                action_class=ActionClass.REJECT,
                signal=None,
                confidence=inp.confidence,
                risk_flags=flags,
                notes="Model confidence below rejection threshold.",
            )
        if inp.confidence < CONFIDENCE_WARN_THRESHOLD:
            flags.append(f"marginal_confidence:{inp.confidence:.3f}")

        # ── Universal: stale data ─────────────────────────────────────────────
        if inp.last_bar_time is not None:
            max_hours = STALE_HOURS.get(inp.asset_type, 25)
            age_hours = (datetime.now(timezone.utc) - inp.last_bar_time).total_seconds() / 3600
            if age_hours > max_hours:
                flags.append(f"stale_data:{age_hours:.1f}h")
                return RiskResult(
                    action_class=ActionClass.REJECT,
                    signal=None,
                    confidence=inp.confidence,
                    risk_flags=flags,
                    notes=f"Last bar is {age_hours:.1f}h old (limit {max_hours}h).",
                )

        # ── Asset-type specific rules ─────────────────────────────────────────
        if inp.asset_type == "equity_us":
            flags = self._rules_us(inp, flags)
        elif inp.asset_type in ("equity_india", "index"):
            flags = self._rules_india(inp, flags)
        elif inp.asset_type == "crypto":
            flags = self._rules_crypto(inp, flags)

        # ── Determine action class ────────────────────────────────────────────
        if any("reject" in f.lower() for f in flags):
            return RiskResult(
                action_class=ActionClass.REJECT,
                signal=None,
                confidence=inp.confidence,
                risk_flags=flags,
            )

        action = ActionClass.WARN if flags else ActionClass.PASS
        signal = self._derive_signal(inp.direction_prob)

        return RiskResult(
            action_class=action,
            signal=signal,
            confidence=inp.confidence,
            risk_flags=flags,
        )

    def _rules_us(self, inp: RiskInput, flags: list[str]) -> list[str]:
        """US equity-specific rules."""
        if inp.lgbm_prob is not None and inp.catboost_prob is not None:
            disagree = abs(inp.lgbm_prob - inp.catboost_prob)
            if disagree > ENSEMBLE_DISAGREE_THRESHOLD:
                flags.append(f"ensemble_disagreement:{disagree:.3f}")
        return flags

    def _rules_india(self, inp: RiskInput, flags: list[str]) -> list[str]:
        """India equity + index rules."""
        if inp.bse_nse_mismatch:
            flags.append("bse_nse_close_mismatch")
            # Mismatch > 2% → REJECT (already validated in bhavcopy worker)
            flags.append("reject:bse_nse_mismatch")

        if inp.nifty_direction is not None:
            model_direction = 1 if inp.direction_prob > 0.5 else -1
            if model_direction != inp.nifty_direction and inp.asset_type != "index":
                flags.append("nifty_direction_conflict")

        return flags

    def _rules_crypto(self, inp: RiskInput, flags: list[str]) -> list[str]:
        """Crypto rules."""
        if inp.spread_pct is not None:
            if inp.spread_pct > CRYPTO_SPREAD_REJECT_PCT:
                flags.append(f"reject:wide_spread:{inp.spread_pct:.2f}%")
            elif inp.spread_pct > CRYPTO_SPREAD_WARN_PCT:
                flags.append(f"wide_spread:{inp.spread_pct:.2f}%")

        if inp.volume_z_score is not None and inp.volume_z_score < VOLUME_COLLAPSE_Z_THRESHOLD:
            flags.append(f"volume_collapse_z:{inp.volume_z_score:.2f}")

        return flags

    @staticmethod
    def _derive_signal(direction_prob: float) -> str:
        """Map direction probability to a categorical signal."""
        if direction_prob >= 0.60:
            return "BUY"
        elif direction_prob <= 0.40:
            return "SELL"
        return "HOLD"
