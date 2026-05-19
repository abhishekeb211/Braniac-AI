"""
Signal Rejection Rules — Phase 8 (Section 21.3 of the TODO checklist).

Every rule returns either None (passes) or a rejection reason string.
The first non-None result causes the signal to be REJECTED.

Rules:
  1. No stop loss or target
  2. RRR below minimum threshold
  3. Data quality failed or adjustment_pending
  4. News source is unverified rumor only
  5. Setup failed backtest (promote_eligible=False and poor metrics)
  6. Pattern is only forming, not confirmed (when pattern is sole trigger)
  7. Corporate action adjustment pending
  8. Conflicting higher-priority PASS signal exists for same symbol
  9. Event risk too high (earnings/regulatory imminent)
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# Minimum risk-reward ratio thresholds per setup template family
_MIN_RRR_DEFAULT: float = 1.5
_MIN_RRR_BY_TEMPLATE: dict[str, float] = {
    "5_ema_reversal": 3.0,
    "inside_bar_breakout": 3.0,
    "traffic_light": 2.0,
    "swing_pullback": 2.0,
}


class RejectionResult:
    """Holds the outcome of a rejection rule evaluation."""

    __slots__ = ("rejected", "reason")

    def __init__(self, rejected: bool, reason: str = "") -> None:
        self.rejected = rejected
        self.reason   = reason

    @classmethod
    def pass_(cls) -> "RejectionResult":
        return cls(False)

    @classmethod
    def reject(cls, reason: str) -> "RejectionResult":
        return cls(True, reason)


class SignalRejectionRules:
    """
    Stateless evaluator for all signal rejection rules.

    Usage::

        rules = SignalRejectionRules(db)
        result = await rules.evaluate(
            asset_id=1,
            direction="BUY",
            entry_price=100.0,
            stop_loss=95.0,
            target_1=110.0,
            setup_id=5,
            pattern_event_id=3,
            data_quality_state="clean",
            event_risk_flag=False,
            score_bundle=bundle,
        )
        if result.rejected:
            print(result.reason)
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def evaluate(
        self,
        asset_id: int,
        direction: str,
        entry_price: Optional[float],
        stop_loss: Optional[float],
        target_1: Optional[float],
        setup_id: Optional[int] = None,
        pattern_event_id: Optional[int] = None,
        data_quality_state: str = "unknown",
        event_risk_flag: bool = False,
        score_bundle=None,  # ScoreBundle — optional
        template_name: Optional[str] = None,
    ) -> RejectionResult:
        """Run all rejection rules in priority order. Returns first failure."""

        # Rule 1: No stop loss or target
        r = self._rule_missing_sl_target(entry_price, stop_loss, target_1)
        if r.rejected:
            return r

        # Rule 2: RRR below threshold
        r = self._rule_rrr(entry_price, stop_loss, target_1, direction, template_name)
        if r.rejected:
            return r

        # Rule 3 & 7: Data quality failed / adjustment pending
        r = self._rule_data_quality(data_quality_state)
        if r.rejected:
            return r

        # Rule 4: News sources all unverified rumors
        r = await self._rule_news_sources(asset_id)
        if r.rejected:
            return r

        # Rule 5: Setup failed backtest
        if setup_id is not None:
            r = await self._rule_backtest(setup_id)
            if r.rejected:
                return r

        # Rule 6: Pattern is only forming (not confirmed)
        if pattern_event_id is not None:
            r = await self._rule_pattern_confirmed(pattern_event_id)
            if r.rejected:
                return r

        # Rule 8: Conflicting higher-priority PASS signal
        r = await self._rule_conflicting_signal(asset_id, direction)
        if r.rejected:
            return r

        # Rule 9: Event risk too high
        r = self._rule_event_risk(event_risk_flag, score_bundle)
        if r.rejected:
            return r

        return RejectionResult.pass_()

    # ── Individual rules ──────────────────────────────────────────────────────

    @staticmethod
    def _rule_missing_sl_target(
        entry_price: Optional[float],
        stop_loss: Optional[float],
        target_1: Optional[float],
    ) -> RejectionResult:
        if entry_price is None:
            return RejectionResult.reject("Entry price is missing — cannot generate signal without an entry level.")
        if stop_loss is None:
            return RejectionResult.reject("Stop loss is missing — signal rejected to protect capital.")
        if target_1 is None:
            return RejectionResult.reject("Target price is missing — no reward target defined.")
        return RejectionResult.pass_()

    @staticmethod
    def _rule_rrr(
        entry_price: Optional[float],
        stop_loss: Optional[float],
        target_1: Optional[float],
        direction: str,
        template_name: Optional[str],
    ) -> RejectionResult:
        if not (entry_price and stop_loss and target_1):
            return RejectionResult.pass_()  # Handled by rule 1

        risk   = abs(float(entry_price) - float(stop_loss))
        reward = abs(float(target_1) - float(entry_price))

        if risk == 0:
            return RejectionResult.reject("Stop loss equals entry price — risk is zero.")

        rrr = reward / risk

        # Custom Rule: if stop loss is set to 50 points, expected profit target must be at least 20–30% larger than stop loss (RRR >= 1.4)
        if abs(risk - 50.0) < 1e-2:
            if rrr < 1.4:
                return RejectionResult.reject(
                    f"Stop loss is set to 50 points, but RRR {rrr:.2f} is below the required 1.4:1 to 1.6:1 (profit target must be at least 20-30% larger than stop loss)."
                )

        min_rrr = _MIN_RRR_BY_TEMPLATE.get(template_name or "", _MIN_RRR_DEFAULT)

        if rrr < min_rrr:
            return RejectionResult.reject(
                f"RRR {rrr:.2f} is below minimum {min_rrr:.1f} for template "
                f"'{template_name or 'default'}'."
            )
        return RejectionResult.pass_()

    @staticmethod
    def _rule_data_quality(state: str) -> RejectionResult:
        blocking_states = {"failed", "stale", "incomplete", "adjustment_pending", "missing"}
        if state in blocking_states:
            return RejectionResult.reject(
                f"Data quality state is '{state}' — signal blocked until data is clean."
            )
        return RejectionResult.pass_()

    async def _rule_news_sources(self, asset_id: int) -> RejectionResult:
        """
        Reject only when ALL recent news for this asset comes from
        unverified tier-4 sources with no official/verified articles present.
        """
        from market_ai.db.models import NewsEvent

        cutoff = datetime.now(timezone.utc) - timedelta(days=7)

        result = await self.db.execute(
            select(NewsEvent.source_tier, NewsEvent.verified)
            .where(
                NewsEvent.asset_id == asset_id,
                NewsEvent.published_at >= cutoff,
                NewsEvent.content_rights_status != "blocked",
            )
        )
        rows = result.all()
        if not rows:
            return RejectionResult.pass_()  # No news — OK, other signals still valid

        # If ANY verified or tier ≤ 3 source exists, news is acceptable
        for tier, verified in rows:
            if verified or (tier is not None and tier <= 3):
                return RejectionResult.pass_()

        return RejectionResult.reject(
            "All recent news comes from unverified tier-4 sources only — "
            "signal not supported by credible information."
        )

    async def _rule_backtest(self, setup_id: int) -> RejectionResult:
        """Reject if the setup's most recent completed backtest is clearly poor."""
        from market_ai.db.models import BacktestRun

        result = await self.db.execute(
            select(BacktestRun)
            .where(
                BacktestRun.setup_id == setup_id,
                BacktestRun.status == "completed",
            )
            .order_by(desc(BacktestRun.created_at))
            .limit(1)
        )
        run = result.scalar_one_or_none()
        if run is None:
            return RejectionResult.pass_()  # No backtest data — not a blocking reason

        metrics = run.metrics or {}
        profit_factor = metrics.get("profit_factor", 1.0)
        win_rate      = metrics.get("win_rate", 0.5)

        # Hard reject thresholds
        if profit_factor < 0.8 and win_rate < 0.35:
            return RejectionResult.reject(
                f"Setup backtest failed: profit_factor={profit_factor:.2f}, "
                f"win_rate={win_rate:.0%}. Setup does not meet promotion criteria."
            )
        return RejectionResult.pass_()

    async def _rule_pattern_confirmed(self, pattern_event_id: int) -> RejectionResult:
        """Reject if the linked pattern event is still in 'forming' state."""
        from market_ai.db.models import PatternEvent

        result = await self.db.execute(
            select(PatternEvent.status)
            .where(PatternEvent.id == pattern_event_id)
        )
        status = result.scalar_one_or_none()
        if status == "forming":
            return RejectionResult.reject(
                "Linked chart pattern is still forming (not confirmed) — "
                "signal deferred until pattern confirmation."
            )
        return RejectionResult.pass_()

    async def _rule_conflicting_signal(
        self, asset_id: int, direction: str
    ) -> RejectionResult:
        """
        Reject if a live PASS signal in the opposite direction exists for this asset
        created within the last 24 hours.
        """
        from market_ai.db.models import Signal

        opposite = "SELL" if direction == "BUY" else "BUY"
        cutoff = datetime.now(timezone.utc) - timedelta(hours=24)

        result = await self.db.execute(
            select(Signal.id)
            .where(
                Signal.asset_id == asset_id,
                Signal.action_class == "PASS",
                Signal.direction == opposite,
                Signal.created_at >= cutoff,
            )
            .limit(1)
        )
        conflicting = result.scalar_one_or_none()
        if conflicting is not None:
            return RejectionResult.reject(
                f"A conflicting PASS signal in direction '{opposite}' already exists "
                f"(signal id={conflicting}). Opposite signals within 24h are rejected."
            )
        return RejectionResult.pass_()

    @staticmethod
    def _rule_event_risk(event_risk_flag: bool, score_bundle) -> RejectionResult:
        """
        Downgrade to WARN (not REJECT) on event risk — this is handled
        in the signal builder by setting action_class=WARN.
        Only hard-reject if both event_risk AND confidence is very low.
        """
        if not event_risk_flag:
            return RejectionResult.pass_()

        confidence = 0.5
        if score_bundle is not None:
            confidence = score_bundle.overall_confidence()

        if confidence < 0.35:
            return RejectionResult.reject(
                "Event risk is present (upcoming high-impact event) and confidence "
                f"is very low ({confidence:.0%}). Signal rejected."
            )
        # Otherwise: caller should set action_class=WARN
        return RejectionResult.pass_()
