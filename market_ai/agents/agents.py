"""
Remaining agents — lightweight implementations.

AssetResolverAgent    — symbol resolution with disambiguation feedback
DataQualityAgent      — spot-check data freshness and gap detection
PredictionAgent       — thin wrapper around model inference
TechnicalAnalysisAgent — generates human-readable TA summary
SentimentAgent        — stub for FinBERT headline sentiment (Phase 6)
RiskManagerAgent      — exposes RiskManager via agent interface
ExplanationAgent      — produces natural-language explanation of a decision
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# AssetResolverAgent
# ─────────────────────────────────────────────────────────────────────────────

# ─────────────────────────────────────────────────────────────────────────────
# RiskManagerAgent
# ─────────────────────────────────────────────────────────────────────────────

class RiskManagerAgent:
    """
    Thin wrapper over RiskManager that accepts a unified dict input
    and returns the full RiskResult as a serialisable dict.
    """

    def evaluate(
        self,
        signal_dict: dict,
        asset_type: str,
        feature_row: Optional[dict] = None,
    ) -> dict:
        from market_ai.risk.risk_manager import RiskManager, RiskInput

        risk_input = RiskInput(
            internal_symbol=signal_dict.get("symbol", ""),
            asset_type=asset_type,
            direction_prob=float(signal_dict.get("direction_prob", 0.5)),
            confidence=float(signal_dict.get("confidence", 0.0)),
            predicted_return=signal_dict.get("predicted_return"),
            last_bar_time=signal_dict.get("last_bar_time"),
            lgbm_prob=signal_dict.get("lgbm_prob"),
            catboost_prob=signal_dict.get("catboost_prob"),
        )
        risk_result = RiskManager().evaluate(risk_input)
        return {
            "action_class": risk_result.action_class.value,
            "signal": risk_result.signal,
            "confidence": risk_result.confidence,
            "risk_flags": risk_result.risk_flags,
            "notes": risk_result.notes,
        }


# ─────────────────────────────────────────────────────────────────────────────
# ExplanationAgent
# ─────────────────────────────────────────────────────────────────────────────

class ExplanationAgent:
    """
    Produces a deterministic natural-language explanation from a decision dict.
    Uses a template approach — no LLM required, fully offline.
    """

    _SIGNAL_VERB: dict[str, str] = {
        "BUY":  "a bullish signal",
        "SELL": "a bearish signal",
        "HOLD": "a neutral hold signal",
    }

    def explain(self, decision: dict) -> str:
        symbol      = decision.get("display_name") or decision.get("symbol", "the asset")
        signal      = str(decision.get("signal", "HOLD")).upper()
        action      = decision.get("action_class", "PASS")
        confidence  = decision.get("confidence", 0.0)
        risk_flags  = decision.get("risk_flags") or []
        sentiment   = (decision.get("sentiment") or {}).get("sentiment", "neutral")
        direction_p = decision.get("direction_prob", 0.5)

        verb     = self._SIGNAL_VERB.get(signal, f"a {signal.lower()} signal")
        conf_pct = round(confidence * 100, 1)
        dir_pct  = round(direction_p * 100, 1)

        parts: list[str] = [
            f"The model generated {verb} for {symbol} "
            f"with {conf_pct}% confidence (directional probability: {dir_pct}%).",
        ]

        if action == "REJECT":
            parts.append("The risk manager rejected this signal.")
        elif action == "WARN":
            parts.append("The risk manager approved this signal with warnings.")
        else:
            parts.append("The risk manager cleared this signal.")

        if risk_flags:
            parts.append("Risk flags raised: " + "; ".join(risk_flags) + ".")

        if sentiment not in ("neutral", "NEUTRAL"):
            parts.append(f"Headline sentiment for this asset is {sentiment.lower()}.")

        patterns = decision.get("detected_patterns", [])
        if patterns:
            parts.append(f"Technical patterns supporting this: {', '.join(patterns)}.")

        if not decision.get("live_trading_enabled", False):
            parts.append("Live trading is disabled — this is a research signal only.")

        return " ".join(parts)


# ─────────────────────────────────────────────────────────────────────────────
# AssetResolverAgent
# ─────────────────────────────────────────────────────────────────────────────

class AssetResolverAgent:
    """Resolves ambiguous user symbols with suggestions."""

    def resolve(self, symbol: str) -> dict:
        from market_ai.data.assets.asset_resolver import resolve_to_record, AssetNotFoundError
        try:
            record = resolve_to_record(symbol)
            return {
                "status": "resolved",
                "internal_symbol": record["internal_symbol"],
                "display_name": record.get("display_symbol", record["internal_symbol"]),
                "asset_type": record["asset_type"],
            }
        except AssetNotFoundError:
            from market_ai.data.assets.symbol_registry import ALL_ASSETS
            suggestions = [
                a.get("display_symbol", a["internal_symbol"]) for a in ALL_ASSETS
                if symbol.upper() in a.get("display_symbol", "").upper()
                or symbol.upper() in a["internal_symbol"].upper()
            ][:5]
            return {
                "status": "not_found",
                "symbol": symbol,
                "suggestions": suggestions,
            }


# ─────────────────────────────────────────────────────────────────────────────
# DataQualityAgent
# ─────────────────────────────────────────────────────────────────────────────

class DataQualityAgent:
    """Checks data freshness and detects gaps."""

    def __init__(self, db) -> None:
        self.db = db

    async def check(self, internal_symbol: str) -> dict:
        from sqlalchemy import select
        from market_ai.db.models import Asset, OhlcvBar, DataSourceAudit

        result = await self.db.execute(
            select(Asset).where(Asset.internal_symbol == internal_symbol)
        )
        asset = result.scalar_one_or_none()
        if asset is None:
            return {"status": "asset_not_found", "symbol": internal_symbol}

        bars_result = await self.db.execute(
            select(OhlcvBar)
            .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == "1d")
            .order_by(OhlcvBar.time.desc())
            .limit(30)
        )
        bars = bars_result.scalars().all()
        if not bars:
            return {"status": "no_data", "symbol": internal_symbol}

        last_time = bars[0].time
        age_hours = (datetime.now(timezone.utc) - last_time.replace(tzinfo=timezone.utc)).total_seconds() / 3600

        return {
            "status": "ok",
            "symbol": internal_symbol,
            "last_bar_time": last_time.isoformat(),
            "age_hours": round(age_hours, 1),
            "bar_count_last_30d": len(bars),
            "data_fresh": age_hours < 30,
        }


# ─────────────────────────────────────────────────────────────────────────────
# PredictionAgent
# ─────────────────────────────────────────────────────────────────────────────

class PredictionAgent:
    """Thin wrapper around DB-stored predictions."""

    def __init__(self, db) -> None:
        self.db = db

    async def get_latest(self, internal_symbol: str) -> Optional[dict]:
        from sqlalchemy import select
        from market_ai.db.models import Asset, Prediction

        asset_result = await self.db.execute(
            select(Asset).where(Asset.internal_symbol == internal_symbol)
        )
        asset = asset_result.scalar_one_or_none()
        if asset is None:
            return None

        pred_result = await self.db.execute(
            select(Prediction)
            .where(Prediction.asset_id == asset.id)
            .order_by(Prediction.prediction_date.desc())
            .limit(1)
        )
        pred = pred_result.scalar_one_or_none()
        if pred is None:
            return None

        return {
            "symbol": internal_symbol,
            "model_name": pred.model_name,
            "prediction_date": pred.prediction_date.isoformat(),
            "direction_prob": float(pred.direction_prob) if pred.direction_prob else None,
            "predicted_return": float(pred.predicted_return) if pred.predicted_return else None,
            "confidence": float(pred.confidence) if pred.confidence else None,
            "signal": pred.signal,
        }


# ─────────────────────────────────────────────────────────────────────────────
# TechnicalAnalysisAgent
# ─────────────────────────────────────────────────────────────────────────────

class TechnicalAnalysisAgent:
    """Generates a concise TA summary from feature values."""

    def summarise(self, feature_row: dict) -> dict:
        signals = []

        rsi = feature_row.get("rsi_14")
        if rsi is not None:
            if rsi > 70:
                signals.append({"indicator": "RSI", "value": round(rsi, 2), "signal": "OVERBOUGHT"})
            elif rsi < 30:
                signals.append({"indicator": "RSI", "value": round(rsi, 2), "signal": "OVERSOLD"})

        macd = feature_row.get("macd")
        macd_signal = feature_row.get("macd_signal")
        if macd is not None and macd_signal is not None:
            cross = "BULLISH_CROSS" if macd > macd_signal else "BEARISH_CROSS"
            signals.append({"indicator": "MACD", "value": round(macd - macd_signal, 4), "signal": cross})

        sma20  = feature_row.get("sma_20")
        sma200 = feature_row.get("sma_200")
        close  = feature_row.get("close")
        if sma20 and sma200 and close:
            above_both = close > sma20 > sma200
            signals.append({
                "indicator": "SMA_TREND",
                "signal": "UPTREND" if above_both else "DOWNTREND",
            })

        # Pattern mapping
        detected_patterns = []
        pattern_map = {
            "cdl_doji": "Doji",
            "cdl_bull_engulfing": "Bullish Engulfing",
            "cdl_bear_engulfing": "Bearish Engulfing",
            "cdl_hammer": "Hammer",
            "cdl_shooting_star": "Shooting Star",
            "pat_double_top": "Double Top",
            "pat_double_bottom": "Double Bottom",
            "vol_climax_up": "Volume Climax (Up)",
            "vol_climax_down": "Volume Climax (Down)",
            "vol_exhaustion": "Volume Exhaustion"
        }
        
        for key, name in pattern_map.items():
            val = feature_row.get(key, 0)
            if val != 0:
                detected_patterns.append(name)
                signals.append({"indicator": "PATTERN", "signal": name})

        return {
            "indicator_signals": signals,
            "detected_patterns": detected_patterns,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


# ─────────────────────────────────────────────────────────────────────────────
# SentimentAgent  (Phase 6 stub)
# ─────────────────────────────────────────────────────────────────────────────

class SentimentAgent:
    """
    FinBERT headline sentiment analyser.

    Calls the module-level FinBertAnalyser singleton from
    market_ai/sentiment/finbert.py.  Falls back to a neutral stub
    when torch/transformers are not installed.
    """

    def analyse(self, headlines: list[str]) -> dict:
        try:
            from market_ai.sentiment.finbert import get_analyser
            analyser = get_analyser()
            return analyser.analyse(headlines)
        except Exception as exc:
            logger.warning("SentimentAgent.analyse() fallback to neutral: %s", exc)
            return {
                "sentiment": "neutral",
                "positive": 0.0,
                "negative": 0.0,
                "neutral": 1.0,
                "headlines_analysed": len(headlines),
                "model": "unavailable",
            }

    async def analyse_for_asset(self, symbol: str, asset_type: str) -> dict:
        """Fetch headlines and run FinBERT for a given asset."""
        try:
            from market_ai.sentiment.finbert import get_analyser
            analyser = get_analyser()
            return await analyser.analyse_for_asset(symbol, asset_type)
        except Exception as exc:
            logger.warning("SentimentAgent.analyse_for_asset() fallback: %s", exc)
            return {
                "sentiment": "neutral",
                "positive": 0.0,
                "negative": 0.0,
                "neutral": 1.0,
                "headlines_analysed": 0,
                "model": "unavailable",
            }
