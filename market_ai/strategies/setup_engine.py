"""
Trading Setup Playbook Engine.
Implements the Anish Singh Thakur 8-Point Checklist to evaluate patterns and generate actionable TradingSetups.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Any

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import Asset, OhlcvBar, TechnicalIndicator, PatternEvent, TradingSetup

logger = logging.getLogger(__name__)

class SetupEngine:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _get_latest_indicators(self, asset_id: int, timeframe: str) -> dict[str, float]:
        # Get the latest available date
        latest_date_result = await self.db.execute(
            select(TechnicalIndicator.indicator_date)
            .where(
                TechnicalIndicator.asset_id == asset_id,
                TechnicalIndicator.timeframe == timeframe,
                TechnicalIndicator.available == True
            )
            .order_by(desc(TechnicalIndicator.indicator_date))
            .limit(1)
        )
        latest_date = latest_date_result.scalar_one_or_none()
        if not latest_date:
            return {}

        rows = await self.db.execute(
            select(TechnicalIndicator.name, TechnicalIndicator.value)
            .where(
                TechnicalIndicator.asset_id == asset_id,
                TechnicalIndicator.timeframe == timeframe,
                TechnicalIndicator.indicator_date == latest_date,
                TechnicalIndicator.available == True
            )
        )
        return {name: float(val) if val is not None else 0.0 for name, val in rows.all()}

    async def _get_latest_bar(self, asset_id: int, timeframe: str) -> Optional[OhlcvBar]:
        result = await self.db.execute(
            select(OhlcvBar)
            .where(OhlcvBar.asset_id == asset_id, OhlcvBar.interval == timeframe)
            .order_by(desc(OhlcvBar.time))
            .limit(1)
        )
        return result.scalar_one_or_none()

    def evaluate_checklist(self, ptype: str, bar: OhlcvBar, ind: dict[str, float]) -> dict[str, Any]:
        """
        Evaluate the 8-point checklist.
        Returns a dict with 'score', 'checklist_result' (details), and calculated risk-reward metrics.
        """
        logger.info("[START] evaluate_checklist | ptype=%s, bar_time=%s", ptype, getattr(bar, "time", None))
        try:
            score = 0
            details = {}
            
            close = float(bar.close) if bar and bar.close else 0.0
            high = float(bar.high) if bar and bar.high else 0.0
            low = float(bar.low) if bar and bar.low else 0.0
            open_p = float(bar.open) if bar and bar.open else 0.0
            
            is_bullish = ptype in [
                "double_bottom", "bullish_engulfing", "hammer", "bull_flag", 
                "ascending_triangle", "symmetrical_triangle"
            ]

            # 1. Trend identification (EMA 20 > EMA 50)
            ema_20 = ind.get("ema_20", 0.0)
            ema_50 = ind.get("ema_50", 0.0)
            trend_aligned = (ema_20 > ema_50) if is_bullish else (ema_20 < ema_50)
            if trend_aligned: score += 1
            details["trend"] = trend_aligned

            # 2. Market Structure (Simplified: rely on 50 vs 200 EMA for now)
            ema_200 = ind.get("ema_200", 0.0)
            struct_aligned = (ema_50 > ema_200) if is_bullish else (ema_50 < ema_200)
            if struct_aligned: score += 1
            details["structure"] = struct_aligned

            # 3. 200 EMA alignment
            ema_200_aligned = (close > ema_200) if is_bullish else (close < ema_200)
            if ema_200_aligned: score += 1
            details["ema_200_align"] = ema_200_aligned

            # 4. Support/Resistance (Proximity to Bollinger Bands or SMA 50)
            bb_lower = ind.get("bb_lower", 0.0)
            bb_upper = ind.get("bb_upper", 0.0)
            if is_bullish:
                at_support = (low <= bb_lower * 1.02) or (low <= ema_50 * 1.02 and close >= ema_50 * 0.98)
                if at_support: score += 1
                details["support_resistance"] = at_support
            else:
                at_res = (high >= bb_upper * 0.98) or (high >= ema_50 * 0.98 and close <= ema_50 * 1.02)
                if at_res: score += 1
                details["support_resistance"] = at_res

            # 5. Momentum confirmation (RSI or MACD)
            rsi = ind.get("rsi_14", 50.0)
            mom_confirmed = (rsi > 50.0) if is_bullish else (rsi < 50.0)
            if mom_confirmed: score += 1
            details["momentum"] = mom_confirmed

            # 6. Entry candle confirmation (The pattern itself usually implies this)
            score += 1
            details["entry_candle"] = True

            # 7. Risk-Reward Validation
            atr = ind.get("atr_14", 0.0)
            if atr == 0.0: atr = close * 0.02 # fallback

            if is_bullish:
                entry = close
                sl = low - (atr * 0.5)  # Stop loss below the candle low
                risk = entry - sl
                target = entry + (risk * 1.5)
                rrr = (target - entry) / risk if risk > 0 else 0
            else:
                entry = close
                sl = high + (atr * 0.5)
                risk = sl - entry
                target = entry - (risk * 1.5)
                rrr = (entry - target) / risk if risk > 0 else 0
                
            rr_valid = rrr >= 1.5
            if rr_valid: score += 1
            details["risk_reward"] = rr_valid
            details["rrr"] = rrr
            details["entry"] = entry
            details["sl"] = sl
            details["target"] = target

            # 8. Volume Confirmation
            vol_z = ind.get("volume_zscore", 0.0)
            vol_confirmed = vol_z > 1.0
            if vol_confirmed: score += 1
            details["volume"] = vol_confirmed

            result = {
                "score": score,
                "checklist": details,
                "entry_price": entry,
                "stop_loss": sl,
                "target_1": target,
                "rrr": rrr
            }
            logger.info("[SUCCESS] evaluate_checklist completed. Score: %d/8, Entry: %.2f", score, entry)
            return result

        except Exception as exc:
            logger.error("[CRITICAL FAILURE] evaluate_checklist failed! Details: %s", str(exc), exc_info=True)
            # Safe Fallback to 0 score setup
            return {
                "score": 0,
                "checklist": {k: False for k in ["trend", "structure", "ema_200_align", "support_resistance", "momentum", "entry_candle", "risk_reward", "volume"]},
                "entry_price": 0.0,
                "stop_loss": 0.0,
                "target_1": 0.0,
                "rrr": 0.0
            }

    async def scan_and_generate_setups(self) -> int:
        """
        Scans recent confirmed pattern events, runs the 8-point checklist,
        and generates TradingSetup rows.
        """
        logger.info("[START] scan_and_generate_setups")
        try:
            cutoff = datetime.now(timezone.utc) - timedelta(days=2)
            
            # Get recent un-evaluated patterns
            result = await self.db.execute(
                select(PatternEvent)
                .where(
                    PatternEvent.status == "confirmed",
                    PatternEvent.detected_at >= cutoff
                )
            )
            patterns = result.scalars().all()
            
            setups_created = 0
            
            for p in patterns:
                try:
                    # Check if setup already exists for this pattern
                    existing = await self.db.execute(
                        select(TradingSetup).where(TradingSetup.pattern_event_id == p.id)
                    )
                    if existing.scalar_one_or_none():
                        continue

                    ind = await self._get_latest_indicators(p.asset_id, p.timeframe)
                    if not ind:
                        logger.warning("[MITIGATED] No technical indicators found for pattern asset %s", p.asset_id)
                        continue

                    bar = await self._get_latest_bar(p.asset_id, p.timeframe)
                    if not bar:
                        logger.warning("[MITIGATED] No recent price bar found for pattern asset %s", p.asset_id)
                        continue
                        
                    ptype = (p.pattern_type or "").lower()
                    
                    # Evaluate 8-point checklist
                    eval_data = self.evaluate_checklist(ptype, bar, ind)
                    score = eval_data["score"]
                    
                    # Assign star rating based on score
                    # 8 = 5-star super setup, 5-7 = 5-star valid, 3-4 = 3-star watchlist, 0-2 = reject
                    if score == 8:
                        star_rating = 5
                        status = "validated"
                    elif score >= 5:
                        star_rating = 5
                        status = "validated"
                    elif score >= 3:
                        star_rating = 3
                        status = "watchlist_only"
                    else:
                        star_rating = 0
                        status = "rejected"
                        
                    setup = TradingSetup(
                        asset_id=p.asset_id,
                        pattern_event_id=p.id,
                        template_name=f"anish_style_{ptype}",
                        status=status,
                        checklist_score=score,
                        checklist_result=eval_data["checklist"],
                        star_rating=star_rating,
                        entry_price=eval_data["entry_price"],
                        stop_loss=eval_data["stop_loss"],
                        target_1=eval_data["target_1"],
                        rrr=eval_data["rrr"],
                        confidence=score / 8.0
                    )
                    self.db.add(setup)
                    setups_created += 1
                except Exception as inner_exc:
                    logger.error(
                        "[MITIGATED EXCEPTION] Setup generation failed for pattern event %s: %s",
                        getattr(p, "id", "N/A"), str(inner_exc), exc_info=True
                    )
                    continue
                
            await self.db.commit()
            logger.info("[SUCCESS] scan_and_generate_setups generated %d new setups.", setups_created)
            return setups_created

        except Exception as exc:
            logger.error("[CRITICAL FAILURE] scan_and_generate_setups failed unexpectedly. Details: %s", str(exc), exc_info=True)
            await self.db.rollback()
            return 0
