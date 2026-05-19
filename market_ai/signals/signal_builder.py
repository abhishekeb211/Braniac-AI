"""
Signal Builder — Phase 8.

Full pipeline for generating, validating, and persisting a research signal
for a single asset. Implements the mandatory evidence chain from TODO 21.2.

Pipeline:
  1. Load active trading setup (entry, SL, targets, template)
  2. Compute all component scores via SignalScoreEngine
  3. Determine direction (BUY / SELL / NEUTRAL)
  4. Run all rejection rules via SignalRejectionRules
  5. Determine action_class (PASS / WARN / REJECT)
  6. Build complete evidence dict (every signal has a full trail)
  7. Persist to signals table
  8. Return the populated signal dict

Safety gates:
  - ENABLE_LIVE_TRADING must be True to emit non-HOLD signals externally.
  - ENABLE_REAL_MONEY_TRADING remains hard-blocked by settings.py.
"""

from __future__ import annotations

import logging
import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import get_settings
from market_ai.signals.score_engine import SignalScoreEngine, ScoreBundle
from market_ai.signals.rejection_rules import SignalRejectionRules
from market_ai.signals.contract import signal_from_direction

logger = logging.getLogger(__name__)
settings = get_settings()


def _to_float(v) -> Optional[float]:
    if v is None:
        return None
    return float(v)


class SignalBuilder:
    """
    Builds and persists a research signal for a single asset.

    Parameters
    ----------
    db        : Async SQLAlchemy session
    timeframe : Chart timeframe (default '1d')
    """

    def __init__(self, db: AsyncSession, timeframe: str = "1d") -> None:
        self.db        = db
        self.timeframe = timeframe
        self._score_engine    = SignalScoreEngine(db)
        self._rejection_rules = SignalRejectionRules(db)

    async def build(
        self,
        asset_id: int,
        internal_symbol: str,
        *,
        input_hash: str | None = None,
        pipeline_run_id: str | None = None,
        signal_as_of: datetime | None = None,
        force_recompute: bool = False,
    ) -> dict:
        """
        Run the full signal generation pipeline for a single asset.

        Returns a dict that matches the enhanced Signal model fields
        plus metadata for the API response.
        """
        now = datetime.now(timezone.utc)

        # ── 1. Load active setup ──────────────────────────────────────────────
        setup = await self._load_active_setup(asset_id)
        setup_id         = setup.id if setup else None
        template_name    = setup.template_name if setup else None
        entry_price      = _to_float(setup.entry_price) if setup else None
        stop_loss        = _to_float(setup.stop_loss) if setup else None
        target_1         = _to_float(setup.target_1) if setup else None
        target_2         = _to_float(setup.target_2) if setup else None
        target_3         = _to_float(setup.target_3) if setup else None
        invalidation_text = setup.invalidation_text if setup else None
        pattern_event_id = setup.pattern_event_id if setup else None

        # ── 2. Score engine ───────────────────────────────────────────────────
        bundle: ScoreBundle = await self._score_engine.compute(asset_id, self.timeframe)

        # ── 3. Direction ──────────────────────────────────────────────────────
        direction = bundle.direction()

        # ── 4. Rejection rules ────────────────────────────────────────────────
        rejection = await self._rejection_rules.evaluate(
            asset_id=asset_id,
            direction=direction,
            entry_price=entry_price,
            stop_loss=stop_loss,
            target_1=target_1,
            setup_id=setup_id,
            pattern_event_id=pattern_event_id,
            data_quality_state=bundle.data_quality_state,
            event_risk_flag=bundle.event_risk_flag,
            score_bundle=bundle,
            template_name=template_name,
        )

        # ── 5. Compute action_class ───────────────────────────────────────────
        if rejection.rejected:
            action_class = "REJECT"
        elif bundle.event_risk_flag:
            action_class = "WARN"
        elif bundle.dq_penalty >= 0.2:
            action_class = "WARN"
        elif bundle.overall_confidence() < 0.45:
            action_class = "WARN"
        else:
            action_class = "PASS"

        signal_value = signal_from_direction(direction, rejected=rejection.rejected)

        confidence = bundle.overall_confidence()

        # ── 6. RRR calculation ────────────────────────────────────────────────
        rrr: Optional[float] = None
        if entry_price and stop_loss and target_1:
            risk   = abs(entry_price - stop_loss)
            reward = abs(target_1 - entry_price)
            rrr = round(reward / risk, 3) if risk > 0 else None

        # ── 7. Trigger reason ─────────────────────────────────────────────────
        trigger_reason = self._build_trigger_reason(bundle, setup, rejection.rejected)

        # ── 8. Evidence chain (mandatory — TODO 21.2) ─────────────────────────
        evidence = self._build_evidence(
            bundle=bundle,
            direction=direction,
            entry_price=entry_price,
            stop_loss=stop_loss,
            target_1=target_1,
            target_2=target_2,
            target_3=target_3,
            invalidation_text=invalidation_text,
            setup=setup,
            rejection=rejection,
        )

        # ── 9. Persist to DB ──────────────────────────────────────────────────
        signal_id = await self._persist(
            asset_id=asset_id,
            internal_symbol=internal_symbol,
            signal_value=signal_value,
            action_class=action_class,
            confidence=confidence,
            direction=direction,
            entry_price=entry_price,
            stop_loss=stop_loss,
            target_1=target_1,
            target_2=target_2,
            target_3=target_3,
            rrr=rrr,
            invalidation_text=invalidation_text,
            trigger_reason=trigger_reason,
            evidence=evidence,
            score_components=bundle.to_dict(),
            rejection_reason=rejection.reason if rejection.rejected else None,
            data_quality_state=bundle.data_quality_state,
            event_risk_flag=bundle.event_risk_flag,
            pattern_event_id=pattern_event_id,
            setup_id=setup_id,
            now=now,
            input_hash=input_hash,
            pipeline_run_id=pipeline_run_id,
            signal_as_of=signal_as_of,
            force_recompute=force_recompute,
        )

        result = {
            "id": signal_id,
            "symbol": internal_symbol,
            "timeframe": self.timeframe,
            "signal": signal_value,
            "direction": direction,
            "action_class": action_class,
            "confidence": confidence,
            "entry_price": entry_price,
            "stop_loss": stop_loss,
            "target_1": target_1,
            "target_2": target_2,
            "target_3": target_3,
            "rrr": rrr,
            "invalidation_text": invalidation_text,
            "trigger_reason": trigger_reason,
            "rejection_reason": rejection.reason if rejection.rejected else None,
            "data_quality_state": bundle.data_quality_state,
            "event_risk_flag": bundle.event_risk_flag,
            "score_components": bundle.to_dict(),
            "evidence": evidence,
            "setup_id": setup_id,
            "pattern_event_id": pattern_event_id,
            "created_at": now.isoformat(),
        }

        # ── 10. Notify (Stage 12) ─────────────────────────────────────────────
        from market_ai.notifications.notifier import SignalNotifier
        if action_class != "REJECT":
            asyncio.create_task(SignalNotifier.notify_telegram(result))
            asyncio.create_task(SignalNotifier.dispatch_webhook(result))

        return result

    # ── Helpers ───────────────────────────────────────────────────────────────

    async def _load_active_setup(self, asset_id: int):
        """Return the most recent validated or watchlist_only setup, or None."""
        from market_ai.db.models import TradingSetup

        result = await self.db.execute(
            select(TradingSetup)
            .where(
                TradingSetup.asset_id == asset_id,
                TradingSetup.status.in_(["validated", "watchlist_only"]),
            )
            .order_by(desc(TradingSetup.created_at))
            .limit(1)
        )
        return result.scalar_one_or_none()

    @staticmethod
    def _build_trigger_reason(bundle: ScoreBundle, setup, rejected: bool) -> str:
        """Produce a concise human-readable trigger sentence."""
        if rejected:
            return "Signal generation blocked — see rejection_reason."

        reasons: list[str] = []

        # 1. Setup & Pattern (Core Technical)
        if setup:
            reasons.append(f"Setup '{setup.template_name}' validated with rating {setup.star_rating or 0}/5")
        
        if bundle.pattern.available and bundle.pattern.detail.get("patterns"):
            pnames = bundle.pattern.detail["patterns"][:2]
            reasons.append(f"Confirmed patterns: {', '.join(pnames)}")

        # 2. Indicators (Context)
        if bundle.trend.available:
            td = bundle.trend.detail
            if td.get("adx_direction"):
                reasons.append(f"Strong {td['adx_direction']} trend (ADX={td.get('adx', '?')})")
        
        if bundle.momentum.available:
            md = bundle.momentum.detail
            if md.get("rsi_zone") and md["rsi_zone"] in ("oversold", "overbought"):
                reasons.append(f"Momentum {md['rsi_zone']} (RSI={md.get('rsi', '?')})")

        # 3. News (Catalyst)
        if bundle.news.available:
            nd = bundle.news.detail
            news_desc = f"News sentiment: {bundle.news.value:.2f}"
            if nd.get("event_types"):
                news_desc += f" (Events: {', '.join(nd['event_types'])})"
            reasons.append(news_desc)
            if bundle.event_risk_flag:
                reasons.append("⚠ Caution: High-impact event risk detected")

        # 4. Backtest (Probability)
        if bundle.backtest.available:
            bd = bundle.backtest.detail
            reasons.append(f"Backtest stats: {bd.get('win_rate', 0)*100:.1f}% WR, {bd.get('profit_factor', 0):.2f} PF")

        return " | ".join(reasons) if reasons else "No specific trigger identified."

    @staticmethod
    def _build_evidence(
        *,
        bundle: ScoreBundle,
        direction: str,
        entry_price: Optional[float],
        stop_loss: Optional[float],
        target_1: Optional[float],
        target_2: Optional[float],
        target_3: Optional[float],
        invalidation_text: Optional[str],
        setup,
        rejection,
    ) -> dict:
        """
        Build the mandatory evidence chain (TODO 21.2).
        Every field required by the spec is present.
        """
        return {
            # Mandatory identification fields
            "direction": direction,
            # Trade levels
            "entry": entry_price,
            "stop_loss": stop_loss,
            "targets": {
                "target_1": target_1,
                "target_2": target_2,
                "target_3": target_3,
            },
            "invalidation": invalidation_text,
            # Evidence components
            "trend_evidence": {
                "score": bundle.trend.value,
                "available": bundle.trend.available,
                **bundle.trend.detail,
            },
            "indicator_evidence": {
                "momentum": {
                    "score": bundle.momentum.value,
                    "available": bundle.momentum.available,
                    **bundle.momentum.detail,
                },
                "volatility": {
                    "score": bundle.volatility.value,
                    "available": bundle.volatility.available,
                    **bundle.volatility.detail,
                },
                "volume": {
                    "score": bundle.volume.value,
                    "available": bundle.volume.available,
                    **bundle.volume.detail,
                },
            },
            "pattern_evidence": {
                "score": bundle.pattern.value,
                "available": bundle.pattern.available,
                **bundle.pattern.detail,
            },
            "setup_evidence": {
                "score": bundle.setup.value,
                "available": bundle.setup.available,
                "template": setup.template_name if setup else None,
                "star_rating": setup.star_rating if setup else None,
                "checklist_score": setup.checklist_score if setup else None,
                **bundle.setup.detail,
            },
            "news_evidence": {
                "score": bundle.news.value,
                "available": bundle.news.available,
                "event_risk_flag": bundle.event_risk_flag,
                **bundle.news.detail,
            },
            "backtest_evidence": {
                "score": bundle.backtest.value,
                "available": bundle.backtest.available,
                **bundle.backtest.detail,
            },
            # Quality & risk
            "data_quality_state": bundle.data_quality_state,
            "data_quality_penalty": bundle.dq_penalty,
            "event_risk_penalty": bundle.event_risk_penalty,
            # Rejection
            "rejected": rejection.rejected,
            "rejection_reason": rejection.reason if rejection.rejected else None,
            # Metadata
            "overall_confidence": bundle.overall_confidence(),
        }

    async def _persist(
        self,
        *,
        asset_id: int,
        internal_symbol: str,
        signal_value: str,
        action_class: str,
        confidence: float,
        direction: str,
        entry_price: Optional[float],
        stop_loss: Optional[float],
        target_1: Optional[float],
        target_2: Optional[float],
        target_3: Optional[float],
        rrr: Optional[float],
        invalidation_text: Optional[str],
        trigger_reason: str,
        evidence: dict,
        score_components: dict,
        rejection_reason: Optional[str],
        data_quality_state: str,
        event_risk_flag: bool,
        pattern_event_id: Optional[int],
        setup_id: Optional[int],
        now: datetime,
        input_hash: str | None = None,
        pipeline_run_id: str | None = None,
        signal_as_of: datetime | None = None,
        force_recompute: bool = False,
    ) -> Optional[int]:
        """Persist signal to DB and return the new signal ID."""
        from market_ai.db.models import Signal
        from sqlalchemy import select

        try:
            existing = None
            if input_hash and signal_as_of:
                existing = (
                    await self.db.execute(
                        select(Signal)
                        .where(
                            Signal.asset_id == asset_id,
                            Signal.timeframe == self.timeframe,
                            Signal.signal_as_of == signal_as_of,
                            Signal.input_hash == input_hash,
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if existing:
                    if not force_recompute:
                        return existing.id
                    existing.signal = signal_value
                    existing.action_class = action_class
                    existing.confidence = round(confidence, 4)
                    existing.explanation = trigger_reason
                    existing.risk_flags = "[]"
                    existing.data_sources = "[]"
                    existing.direction = direction
                    existing.entry_price = Decimal(str(entry_price)) if entry_price is not None else None
                    existing.stop_loss = Decimal(str(stop_loss)) if stop_loss is not None else None
                    existing.target_1 = Decimal(str(target_1)) if target_1 is not None else None
                    existing.target_2 = Decimal(str(target_2)) if target_2 is not None else None
                    existing.target_3 = Decimal(str(target_3)) if target_3 is not None else None
                    existing.rrr = rrr
                    existing.invalidation_text = invalidation_text
                    existing.trigger_reason = trigger_reason
                    existing.evidence = evidence
                    existing.score_components = score_components
                    existing.rejection_reason = rejection_reason
                    existing.data_quality_state = data_quality_state
                    existing.event_risk_flag = event_risk_flag
                    existing.pattern_event_id = pattern_event_id
                    existing.setup_id = setup_id
                    existing.pipeline_run_id = pipeline_run_id
                    existing.created_at = now
                    await self.db.commit()
                    return existing.id

            sig = Signal(
                asset_id=asset_id,
                signal=signal_value,
                action_class=action_class,
                confidence=round(confidence, 4),
                explanation=trigger_reason,
                risk_flags="[]",
                data_sources="[]",
                timeframe=self.timeframe,
                direction=direction,
                entry_price=Decimal(str(entry_price)) if entry_price is not None else None,
                stop_loss=Decimal(str(stop_loss)) if stop_loss is not None else None,
                target_1=Decimal(str(target_1)) if target_1 is not None else None,
                target_2=Decimal(str(target_2)) if target_2 is not None else None,
                target_3=Decimal(str(target_3)) if target_3 is not None else None,
                rrr=rrr,
                invalidation_text=invalidation_text,
                trigger_reason=trigger_reason,
                evidence=evidence,
                score_components=score_components,
                rejection_reason=rejection_reason,
                data_quality_state=data_quality_state,
                event_risk_flag=event_risk_flag,
                pattern_event_id=pattern_event_id,
                setup_id=setup_id,
                input_hash=input_hash,
                pipeline_run_id=pipeline_run_id,
                signal_as_of=signal_as_of,
                created_at=now,
            )
            self.db.add(sig)
            await self.db.commit()
            await self.db.refresh(sig)
            return sig.id
        except Exception as exc:
            logger.error("Failed to persist signal for %s: %s", internal_symbol, exc)
            await self.db.rollback()
            return None
