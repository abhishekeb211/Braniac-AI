"""
Signal Score Engine — Phase 8.

Computes component scores (0.0–1.0) from DB evidence for a single asset:
  - trend_score       : SMA/EMA alignment + ADX direction strength
  - momentum_score    : RSI zone + MACD histogram + Stochastic
  - volatility_score  : Bollinger Band position + ATR normalised
  - volume_score      : OBV trend + volume z-score
  - pattern_score     : Confirmed pattern events (recency-weighted)
  - setup_score       : Validated trading setups (star-rating weighted)
  - news_score        : Recent news sentiment (source-tier weighted)
  - backtest_score    : Setup backtest quality (win rate, profit factor)
  - event_risk_penalty: Upcoming high-risk events (penalises confidence)
  - dq_penalty        : Data quality state (failed/stale reduces confidence)

Each component score has a defined direction bias (bullish / bearish / neutral)
so the builder can determine the overall signal direction.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# ── Score weights for overall confidence computation ──────────────────────────
_WEIGHTS: dict[str, float] = {
    "trend":     0.15,
    "momentum":  0.10,
    "volatility": 0.05,
    "volume":    0.05,
    "pattern":   0.20,
    "setup":     0.15,
    "news":      0.20,
    "backtest":  0.10,
}


@dataclass
class ComponentScore:
    """Single component score with direction bias."""

    value: float           # 0.0 = fully bearish, 0.5 = neutral, 1.0 = fully bullish
    available: bool = True # False if data was missing
    detail: dict = field(default_factory=dict)


@dataclass
class ScoreBundle:
    """All component scores + penalties for a single asset evaluation."""

    trend: ComponentScore = field(default_factory=lambda: ComponentScore(0.5, available=False))
    momentum: ComponentScore = field(default_factory=lambda: ComponentScore(0.5, available=False))
    volatility: ComponentScore = field(default_factory=lambda: ComponentScore(0.5, available=False))
    volume: ComponentScore = field(default_factory=lambda: ComponentScore(0.5, available=False))
    pattern: ComponentScore = field(default_factory=lambda: ComponentScore(0.5, available=False))
    setup: ComponentScore = field(default_factory=lambda: ComponentScore(0.5, available=False))
    news: ComponentScore = field(default_factory=lambda: ComponentScore(0.5, available=False))
    backtest: ComponentScore = field(default_factory=lambda: ComponentScore(0.5, available=False))

    event_risk_penalty: float = 0.0   # 0.0 = no penalty, 1.0 = max penalty
    dq_penalty: float = 0.0           # 0.0 = clean, 0.5 = warning, 1.0 = failed

    data_quality_state: str = "unknown"
    event_risk_flag: bool = False

    def overall_confidence(self) -> float:
        """Weighted average of available components scaled by penalties."""
        total_weight = 0.0
        total_score = 0.0
        component_map = {
            "trend": self.trend,
            "momentum": self.momentum,
            "volatility": self.volatility,
            "volume": self.volume,
            "pattern": self.pattern,
            "setup": self.setup,
            "news": self.news,
            "backtest": self.backtest,
        }
        for name, comp in component_map.items():
            if comp.available:
                w = _WEIGHTS[name]
                total_weight += w
                total_score += w * comp.value

        if total_weight == 0:
            return 0.0

        raw = total_score / total_weight
        # Apply penalties multiplicatively
        penalty = max(self.event_risk_penalty, self.dq_penalty)
        return round(raw * (1.0 - 0.5 * penalty), 4)  # penalty halves confidence at most

    def direction(self) -> str:
        """
        Determine BUY / SELL / NEUTRAL from the weighted directional signal.
        Directional components are: trend, momentum, pattern, setup, news.
        """
        directional_weights = {
            "trend": _WEIGHTS["trend"],
            "momentum": _WEIGHTS["momentum"],
            "pattern": _WEIGHTS["pattern"],
            "setup": _WEIGHTS["setup"],
            "news": _WEIGHTS["news"],
        }
        component_map = {
            "trend": self.trend,
            "momentum": self.momentum,
            "pattern": self.pattern,
            "setup": self.setup,
            "news": self.news,
        }
        total_w = 0.0
        total_s = 0.0
        for name, comp in component_map.items():
            if comp.available:
                w = directional_weights[name]
                total_w += w
                total_s += w * comp.value

        if total_w == 0:
            return "NEUTRAL"

        directional_score = total_s / total_w
        if directional_score >= 0.62:
            return "BUY"
        if directional_score <= 0.38:
            return "SELL"
        return "NEUTRAL"

    def to_dict(self) -> dict:
        return {
            "trend": {"value": self.trend.value, "available": self.trend.available, "detail": self.trend.detail},
            "momentum": {"value": self.momentum.value, "available": self.momentum.available, "detail": self.momentum.detail},
            "volatility": {"value": self.volatility.value, "available": self.volatility.available, "detail": self.volatility.detail},
            "volume": {"value": self.volume.value, "available": self.volume.available, "detail": self.volume.detail},
            "pattern": {"value": self.pattern.value, "available": self.pattern.available, "detail": self.pattern.detail},
            "setup": {"value": self.setup.value, "available": self.setup.available, "detail": self.setup.detail},
            "news": {"value": self.news.value, "available": self.news.available, "detail": self.news.detail},
            "backtest": {"value": self.backtest.value, "available": self.backtest.available, "detail": self.backtest.detail},
            "event_risk_penalty": self.event_risk_penalty,
            "dq_penalty": self.dq_penalty,
            "data_quality_state": self.data_quality_state,
            "event_risk_flag": self.event_risk_flag,
        }


class SignalScoreEngine:
    """
    Loads DB evidence and computes all component scores for a single asset.

    Parameters
    ----------
    db          : Async SQLAlchemy session
    lookback_days : How many days of recency window to use for news/patterns
    """

    def __init__(self, db: AsyncSession, lookback_days: int = 10) -> None:
        self.db = db
        self.lookback_days = lookback_days

    async def compute(self, asset_id: int, timeframe: str = "1d") -> ScoreBundle:
        """Compute full ScoreBundle for the asset."""
        bundle = ScoreBundle()

        # Run all component computations (failures are soft — logged, not raised)
        try:
            indicators = await self._load_latest_indicators(asset_id, timeframe)
            bundle.trend     = self._score_trend(indicators)
            bundle.momentum  = self._score_momentum(indicators)
            bundle.volatility = self._score_volatility(indicators)
            bundle.volume    = self._score_volume(indicators)
        except Exception as exc:
            logger.warning("Indicator scoring failed for asset_id=%d: %s", asset_id, exc)

        try:
            bundle.pattern = await self._score_pattern(asset_id, timeframe)
        except Exception as exc:
            logger.warning("Pattern scoring failed for asset_id=%d: %s", asset_id, exc)

        try:
            bundle.setup = await self._score_setup(asset_id, timeframe)
        except Exception as exc:
            logger.warning("Setup scoring failed for asset_id=%d: %s", asset_id, exc)

        try:
            bundle.news, bundle.event_risk_penalty, bundle.event_risk_flag = await self._score_news(asset_id)
        except Exception as exc:
            logger.warning("News scoring failed for asset_id=%d: %s", asset_id, exc)

        try:
            bundle.backtest = await self._score_backtest(asset_id, timeframe)
        except Exception as exc:
            logger.warning("Backtest scoring failed for asset_id=%d: %s", asset_id, exc)

        try:
            bundle.dq_penalty, bundle.data_quality_state = await self._score_data_quality(asset_id)
        except Exception as exc:
            logger.warning("DQ scoring failed for asset_id=%d: %s", asset_id, exc)

        return bundle

    # ── Indicator loading ─────────────────────────────────────────────────────

    async def _load_latest_indicators(
        self, asset_id: int, timeframe: str
    ) -> dict[str, Optional[float]]:
        """
        Load the single most-recent value per indicator for the asset/timeframe.
        Returns a flat dict: {indicator_name: value}.
        """
        from market_ai.db.models import TechnicalIndicator

        # Get the latest date that has indicator data
        latest_date_result = await self.db.execute(
            select(TechnicalIndicator.indicator_date)
            .where(
                TechnicalIndicator.asset_id == asset_id,
                TechnicalIndicator.timeframe == timeframe,
                TechnicalIndicator.available == True,
            )
            .order_by(desc(TechnicalIndicator.indicator_date))
            .limit(1)
        )
        latest_date = latest_date_result.scalar_one_or_none()
        if latest_date is None:
            return {}

        # Load all indicator values for that date
        rows = await self.db.execute(
            select(TechnicalIndicator.name, TechnicalIndicator.value)
            .where(
                TechnicalIndicator.asset_id == asset_id,
                TechnicalIndicator.timeframe == timeframe,
                TechnicalIndicator.indicator_date == latest_date,
                TechnicalIndicator.available == True,
            )
        )
        return {name: value for name, value in rows.all()}

    # ── Trend score ───────────────────────────────────────────────────────────

    def _score_trend(self, ind: dict) -> ComponentScore:
        """
        Trend score based on SMA/EMA alignment and ADX.
        0.0 = strong downtrend, 0.5 = no trend, 1.0 = strong uptrend.
        """
        signals: list[float] = []
        detail: dict = {}

        # SMA 200 alignment
        sma200 = ind.get("sma_200")
        close  = ind.get("close")
        if sma200 and close:
            above = float(close > sma200)
            signals.append(above)
            detail["close_vs_sma200"] = "above" if above else "below"

        # EMA 20 vs SMA 50 (golden cross proxy)
        ema20 = ind.get("ema_20")
        sma50 = ind.get("sma_50")
        if ema20 and sma50:
            cross = float(ema20 > sma50)
            signals.append(cross)
            detail["ema20_vs_sma50"] = "golden" if cross else "dead"

        # ADX directional bias (+DI vs -DI)
        plus_di  = ind.get("plus_di")
        minus_di = ind.get("minus_di")
        adx      = ind.get("adx")
        if plus_di is not None and minus_di is not None:
            directional = float(plus_di > minus_di)
            if adx and adx > 25:
                # Strong trend — weight more
                signals.append(directional)
                signals.append(directional)
                detail["adx"] = round(adx, 2)
                detail["adx_direction"] = "bullish" if directional else "bearish"
            else:
                signals.append(directional)

        if not signals:
            return ComponentScore(0.5, available=False, detail={"note": "no trend data"})

        value = sum(signals) / len(signals)
        return ComponentScore(round(value, 4), available=True, detail=detail)

    # ── Momentum score ────────────────────────────────────────────────────────

    def _score_momentum(self, ind: dict) -> ComponentScore:
        """RSI zone + MACD cross + Stochastic K."""
        signals: list[float] = []
        detail: dict = {}

        # RSI
        rsi = ind.get("rsi_14")
        if rsi is not None:
            # Map RSI to 0-1 directional: >60 bullish, <40 bearish
            if rsi < 30:
                rsi_score = 0.85   # oversold → bullish reversal
            elif rsi < 40:
                rsi_score = 0.6
            elif rsi < 60:
                rsi_score = 0.5
            elif rsi < 70:
                rsi_score = 0.4
            else:
                rsi_score = 0.15   # overbought → bearish
            signals.append(rsi_score)
            detail["rsi"] = round(rsi, 2)
            detail["rsi_zone"] = (
                "oversold" if rsi < 30 else
                "approaching_oversold" if rsi < 40 else
                "neutral" if rsi < 60 else
                "approaching_overbought" if rsi < 70 else
                "overbought"
            )

        # MACD histogram
        macd_hist = ind.get("macd_histogram")
        if macd_hist is not None:
            macd_score = 0.7 if macd_hist > 0 else 0.3
            signals.append(macd_score)
            detail["macd_histogram"] = round(macd_hist, 4)
            detail["macd_bias"] = "bullish" if macd_hist > 0 else "bearish"

        # Stochastic K
        stoch_k = ind.get("stoch_k")
        if stoch_k is not None:
            if stoch_k < 20:
                stoch_score = 0.8   # oversold
            elif stoch_k > 80:
                stoch_score = 0.2   # overbought
            else:
                stoch_score = 0.5
            signals.append(stoch_score)
            detail["stoch_k"] = round(stoch_k, 2)

        if not signals:
            return ComponentScore(0.5, available=False, detail={"note": "no momentum data"})

        value = sum(signals) / len(signals)
        return ComponentScore(round(value, 4), available=True, detail=detail)

    # ── Volatility score ──────────────────────────────────────────────────────

    def _score_volatility(self, ind: dict) -> ComponentScore:
        """
        Bollinger Band position + ATR.
        Note: volatility score is a *context* score, not purely directional.
        Values near 0.5 are neutral, extremes suggest potential reversals.
        """
        detail: dict = {}

        bb_upper = ind.get("bb_upper")
        bb_lower = ind.get("bb_lower")
        close    = ind.get("close")

        if bb_upper and bb_lower and close and (bb_upper - bb_lower) > 0:
            pct_b = (float(close) - float(bb_lower)) / (float(bb_upper) - float(bb_lower))
            pct_b = max(0.0, min(1.0, pct_b))
            # Near lower band → oversold/bullish bounce; near upper band → overbought/bearish
            # Map: pct_b=0 → score=0.75, pct_b=0.5 → score=0.5, pct_b=1 → score=0.25
            score = 0.75 - (pct_b * 0.5)
            detail["bb_pct_b"] = round(pct_b, 4)
            detail["bb_position"] = (
                "near_lower" if pct_b < 0.2 else
                "near_upper" if pct_b > 0.8 else
                "middle"
            )
            return ComponentScore(round(score, 4), available=True, detail=detail)

        return ComponentScore(0.5, available=False, detail={"note": "no BB data"})

    # ── Volume score ──────────────────────────────────────────────────────────

    def _score_volume(self, ind: dict) -> ComponentScore:
        """OBV directional + volume z-score expansion."""
        signals: list[float] = []
        detail: dict = {}

        # Volume z-score > 1.5 → expansion (confirm direction)
        # We treat expansion as supporting the existing directional signal
        vol_zscore = ind.get("volume_zscore")
        if vol_zscore is not None:
            if abs(vol_zscore) > 1.5:
                detail["volume_expansion"] = True
                detail["volume_zscore"] = round(vol_zscore, 3)
                # High volume on up-trend → bullish; on down-trend → bearish
                # Without close-vs-open we can't determine direction here — neutral boost
                signals.append(0.6)
            else:
                signals.append(0.5)
                detail["volume_expansion"] = False

        # OBV trend proxy: positive OBV → accumulation → bullish
        obv = ind.get("obv")
        if obv is not None:
            # OBV is a cumulative value; we use a positive absolute as proxy for bullish accumulation.
            # This is a rough heuristic when we only have a single snapshot value.
            signals.append(0.6 if obv > 0 else 0.4)
            detail["obv"] = round(float(obv), 2)

        if not signals:
            return ComponentScore(0.5, available=False, detail={"note": "no volume data"})

        value = sum(signals) / len(signals)
        return ComponentScore(round(value, 4), available=True, detail=detail)

    # ── Pattern score ─────────────────────────────────────────────────────────

    async def _score_pattern(self, asset_id: int, timeframe: str) -> ComponentScore:
        """Score from confirmed pattern events within the lookback window."""
        from market_ai.db.models import PatternEvent

        cutoff = datetime.now(timezone.utc) - timedelta(days=self.lookback_days)

        result = await self.db.execute(
            select(PatternEvent)
            .where(
                PatternEvent.asset_id == asset_id,
                PatternEvent.timeframe == timeframe,
                PatternEvent.status == "confirmed",
                PatternEvent.detected_at >= cutoff,
            )
            .order_by(desc(PatternEvent.detected_at))
            .limit(10)
        )
        patterns = result.scalars().all()

        if not patterns:
            return ComponentScore(0.5, available=False, detail={"note": "no confirmed patterns"})

        # Classify patterns as bullish or bearish
        _BULLISH_PATTERNS = {
            "double_bottom", "bullish_engulfing", "hammer", "inverted_hammer",
            "bull_flag", "ascending_triangle", "symmetrical_triangle",
            "morning_star", "three_white_soldiers", "inside_bar_bullish",
            "dragonfly_doji", "piercing_line", "tweezer_bottom", "kicker_bullish",
        }
        _BEARISH_PATTERNS = {
            "double_top", "bearish_engulfing", "shooting_star", "hanging_man",
            "bear_flag", "descending_triangle",
            "evening_star", "three_black_crows", "inside_bar_bearish",
            "gravestone_doji", "dark_cloud_cover", "tweezer_top", "kicker_bearish",
        }

        bullish_score = 0.0
        bearish_score = 0.0
        pattern_names: list[str] = []

        for p in patterns:
            pname = (p.pattern_type or "").lower()
            conf = p.confidence or 0.7
            pattern_names.append(pname)
            if pname in _BULLISH_PATTERNS:
                bullish_score += conf
            elif pname in _BEARISH_PATTERNS:
                bearish_score += conf

        total = bullish_score + bearish_score
        if total == 0:
            return ComponentScore(0.5, available=True, detail={"patterns": pattern_names, "note": "unclassified"})

        # Directional: bullish dominance → score > 0.5
        directional = bullish_score / total  # 0 = all bearish, 1 = all bullish
        # Scale to 0-1: 0→0.1, 0.5→0.5, 1→0.9
        value = 0.1 + directional * 0.8
        return ComponentScore(
            round(value, 4),
            available=True,
            detail={"patterns": pattern_names, "bullish_weight": round(bullish_score, 3), "bearish_weight": round(bearish_score, 3)},
        )

    # ── Setup score ───────────────────────────────────────────────────────────

    async def _score_setup(self, asset_id: int, timeframe: str) -> ComponentScore:
        """Score from the most-recently validated trading setup."""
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
        setup = result.scalar_one_or_none()

        if setup is None:
            return ComponentScore(0.5, available=False, detail={"note": "no active setup"})

        # Star rating → score: 5→0.85, 3→0.65, 0→0.35
        star_to_score = {5: 0.85, 3: 0.65, 0: 0.35}
        base = star_to_score.get(setup.star_rating or 0, 0.5)

        # Validated status > watchlist_only
        if setup.status == "validated":
            base = min(1.0, base + 0.05)

        # Direction hint from setup (BUY setups are bullish > 0.5)
        detail = {
            "setup_id": setup.id,
            "template": setup.template_name,
            "star_rating": setup.star_rating,
            "status": setup.status,
            "checklist_score": setup.checklist_score,
            "rrr": setup.rrr,
        }
        return ComponentScore(round(base, 4), available=True, detail=detail)

    # ── News score ────────────────────────────────────────────────────────────

    async def _score_news(
        self, asset_id: int
    ) -> tuple[ComponentScore, float, bool]:
        """
        Returns (news_component, event_risk_penalty, event_risk_flag).
        event_risk_flag = True if there is a high-risk upcoming event (e.g. earnings).
        """
        from market_ai.db.models import NewsEvent

        cutoff = datetime.now(timezone.utc) - timedelta(days=self.lookback_days)

        result = await self.db.execute(
            select(NewsEvent)
            .where(
                NewsEvent.asset_id == asset_id,
                NewsEvent.published_at >= cutoff,
                NewsEvent.content_rights_status != "blocked",
            )
            .order_by(desc(NewsEvent.published_at))
            .limit(20)
        )
        events = result.scalars().all()

        if not events:
            return ComponentScore(0.5, available=False, detail={"note": "no recent news"}), 0.0, False

        # Score sentiment, weighted by source tier (tier 1 = highest weight)
        tier_weight = {1: 1.0, 2: 0.7, 3: 0.4, 4: 0.1}
        sentiment_map = {"positive": 1.0, "negative": 0.0, "neutral": 0.5}

        total_w = 0.0
        total_s = 0.0
        event_types: list[str] = []

        for ev in events:
            if ev.sentiment is None:
                continue
            w = tier_weight.get(ev.source_tier or 3, 0.4)
            if not ev.verified:
                w *= 0.5   # halve weight for unverified sources
            s = sentiment_map.get(ev.sentiment, 0.5)
            total_w += w
            total_s += w * s
            if ev.event_type:
                event_types.append(ev.event_type)

        event_risk_flag = False
        event_risk_penalty = 0.0

        # Earnings/regulatory events create event risk
        high_risk_types = {"earnings", "regulatory", "legal", "M&A"}
        if any(t in high_risk_types for t in event_types):
            event_risk_flag = True
            event_risk_penalty = 0.3   # 30% confidence penalty

        if total_w == 0:
            return (
                ComponentScore(0.5, available=False, detail={"note": "no scored news"}),
                event_risk_penalty,
                event_risk_flag,
            )

        news_value = total_s / total_w
        # Clamp to [0.1, 0.9] — news alone doesn't drive extreme scores
        news_value = max(0.1, min(0.9, news_value))
        detail = {
            "event_count": len(events),
            "event_types": list(set(event_types)),
            "event_risk": event_risk_flag,
        }
        return (
            ComponentScore(round(news_value, 4), available=True, detail=detail),
            event_risk_penalty,
            event_risk_flag,
        )

    # ── Backtest score ────────────────────────────────────────────────────────

    async def _score_backtest(self, asset_id: int, timeframe: str) -> ComponentScore:
        """Score from the most recently completed backtest for this asset's setups."""
        from market_ai.db.models import BacktestRun, TradingSetup

        # Find the most recent completed backtest run for any setup of this asset
        result = await self.db.execute(
            select(BacktestRun)
            .join(TradingSetup, BacktestRun.setup_id == TradingSetup.id)
            .where(
                TradingSetup.asset_id == asset_id,
                BacktestRun.timeframe == timeframe,
                BacktestRun.status == "completed",
            )
            .order_by(desc(BacktestRun.created_at))
            .limit(1)
        )
        run = result.scalar_one_or_none()

        if run is None:
            return ComponentScore(0.5, available=False, detail={"note": "no completed backtest"})

        metrics = run.metrics or {}
        win_rate    = metrics.get("win_rate", 0.0)
        profit_factor = metrics.get("profit_factor", 1.0)
        expectancy  = metrics.get("expectancy", 0.0)

        # Scoring: win_rate and profit_factor contribute equally
        wr_score = min(1.0, win_rate / 0.65)     # 65% win rate → 1.0
        pf_score = min(1.0, (profit_factor - 1.0) / 1.0)  # PF=2.0 → 1.0
        pf_score = max(0.0, pf_score)

        eligible_boost = 0.1 if run.promote_eligible else 0.0
        value = (wr_score * 0.5 + pf_score * 0.5) * 0.8 + eligible_boost

        detail = {
            "win_rate": round(win_rate, 4),
            "profit_factor": round(profit_factor, 4),
            "expectancy": round(expectancy, 4),
            "promote_eligible": run.promote_eligible,
        }
        return ComponentScore(round(min(1.0, value), 4), available=True, detail=detail)

    # ── Data quality penalty ──────────────────────────────────────────────────

    async def _score_data_quality(self, asset_id: int) -> tuple[float, str]:
        """
        Returns (penalty, state_string).
        clean→0.0, warning→0.2, stale→0.4, incomplete→0.5, failed→1.0.
        """
        from market_ai.db.models import DataQualityCheck

        result = await self.db.execute(
            select(DataQualityCheck)
            .where(DataQualityCheck.asset_id == asset_id)
            .order_by(desc(DataQualityCheck.checked_at))
            .limit(1)
        )
        dq = result.scalar_one_or_none()

        if dq is None:
            return 0.0, "unknown"

        penalty_map = {
            "clean": 0.0,
            "warning": 0.2,
            "stale": 0.4,
            "incomplete": 0.5,
            "failed": 1.0,
            "adjustment_pending": 0.6,
        }
        penalty = penalty_map.get(dq.status, 0.0)
        return penalty, dq.status
