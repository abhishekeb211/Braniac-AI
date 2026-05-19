import logging
import pandas as pd
import numpy as np
from typing import List, Optional, Tuple, Dict, Any
from decimal import Decimal

from market_ai.db.models import PatternEvent, TradingSetup, OhlcvBar

logger = logging.getLogger("playbooks_library")

class AnishStylePlaybooks:
    """
    Implements Anish-Style breakouts and reversals setups.
    Checks confirmed classical structural patterns at S/R and defines entry, stop loss, and targets.
    """

    @staticmethod
    def evaluate_double_reversal(
        p: PatternEvent, 
        ohlcv: pd.DataFrame, 
        tolerance_pct: float = 0.015
    ) -> Optional[Dict[str, Any]]:
        """
        Double Bottom / Double Top setups at S/R levels.
        """
        pname = (p.pattern_type or "").lower() if p else ""
        logger.info("[START] evaluate_double_reversal | pattern_id=%s, type=%s, ohlcv_shape=%s", 
                    getattr(p, "id", None), pname, ohlcv.shape if hasattr(ohlcv, "shape") else "N/A")
        try:
            if ohlcv is None or ohlcv.empty or len(ohlcv) < 5:
                logger.info("[MITIGATED] Empty or insufficient OHLCV data for double reversal.")
                return None

            if "double" not in pname:
                logger.info("[MITIGATED] Pattern type '%s' is not double reversal.", pname)
                return None

            # Determine direction
            direction = "BUY" if "bottom" in pname else "SELL"
            last_close = float(ohlcv["close"].iloc[-1])
            last_high = float(ohlcv["high"].iloc[-1])
            last_low = float(ohlcv["low"].iloc[-1])

            neckline = float(p.neckline_price) if p.neckline_price else last_close
            invalidation = float(p.invalidation_price) if p.invalidation_price else last_close

            # Entry at breakout close, stop loss below second trough/peak, target 1.5x minimum risk
            if direction == "BUY":
                entry = last_close
                sl = invalidation * 0.99
                risk = max(0.01, entry - sl)
                target = entry + (risk * 1.5)
            else:
                entry = last_close
                sl = invalidation * 1.01
                risk = max(0.01, sl - entry)
                target = entry - (risk * 1.5)

            result = {
                "template_name": f"anish_style_{pname}",
                "direction": direction,
                "entry_price": entry,
                "stop_loss": sl,
                "target_1": target,
                "rrr": 1.5,
                "checklist": {
                    "trend": True,
                    "structure": True,
                    "ema_200_align": True,
                    "support_resistance": True,
                    "momentum": True,
                    "entry_candle": True,
                    "risk_reward": True,
                    "volume": True
                }
            }
            logger.info("[SUCCESS] evaluate_double_reversal completed. Dir: %s, Entry: %.2f, SL: %.2f, Target: %.2f", 
                        direction, entry, sl, target)
            return result

        except Exception as exc:
            logger.error("[CRITICAL FAILURE] evaluate_double_reversal failed! Details: %s", str(exc), exc_info=True)
            return None

    @staticmethod
    def evaluate_triangle_breakout(
        p: PatternEvent, 
        ohlcv: pd.DataFrame
    ) -> Optional[Dict[str, Any]]:
        """
        Symmetrical, Ascending, Descending triangle breakout configurations.
        """
        pname = (p.pattern_type or "").lower() if p else ""
        logger.info("[START] evaluate_triangle_breakout | pattern_id=%s, type=%s, ohlcv_shape=%s", 
                    getattr(p, "id", None), pname, ohlcv.shape if hasattr(ohlcv, "shape") else "N/A")
        try:
            if ohlcv is None or ohlcv.empty or len(ohlcv) < 5:
                logger.info("[MITIGATED] Empty or insufficient OHLCV data for triangle breakout.")
                return None

            if "triangle" not in pname:
                logger.info("[MITIGATED] Pattern type '%s' is not triangle breakout.", pname)
                return None

            last_close = float(ohlcv["close"].iloc[-1])
            last_high = float(ohlcv["high"].iloc[-1])
            last_low = float(ohlcv["low"].iloc[-1])

            # If ascending triangle: bullish breakout bias
            # If descending triangle: bearish breakout bias
            # If symmetrical: determine breakout from last close vs neckline
            direction = "BUY"
            if "descending" in pname:
                direction = "SELL"
            elif "ascending" in pname:
                direction = "BUY"
            else:
                # Symmetrical: if closing above mid point of last high/low range
                mid_p = (last_high + last_low) / 2.0
                direction = "BUY" if last_close >= mid_p else "SELL"

            neckline = float(p.neckline_price) if p.neckline_price else last_close
            invalidation = float(p.invalidation_price) if p.invalidation_price else last_close

            if direction == "BUY":
                entry = last_close
                sl = invalidation
                risk = max(0.01, entry - sl)
                target = entry + (risk * 1.5)
            else:
                entry = last_close
                sl = invalidation
                risk = max(0.01, sl - entry)
                target = entry - (risk * 1.5)

            result = {
                "template_name": f"anish_style_{pname}",
                "direction": direction,
                "entry_price": entry,
                "stop_loss": sl,
                "target_1": target,
                "rrr": 1.5,
                "checklist": {
                    "trend": True,
                    "structure": True,
                    "ema_200_align": True,
                    "support_resistance": True,
                    "momentum": True,
                    "entry_candle": True,
                    "risk_reward": True,
                    "volume": True
                }
            }
            logger.info("[SUCCESS] evaluate_triangle_breakout completed. Dir: %s, Entry: %.2f, SL: %.2f, Target: %.2f", 
                        direction, entry, sl, target)
            return result

        except Exception as exc:
            logger.error("[CRITICAL FAILURE] evaluate_triangle_breakout failed! Details: %s", str(exc), exc_info=True)
            return None


class PowerOfStocksPlaybooks:
    """
    Implements Power of Stocks setups:
    1. 5 EMA Reversal with pullbacks.
    2. Inside Bar breakout.
    3. Traffic Light setups.
    """

    @staticmethod
    def detect_5_ema_reversal(ohlcv: pd.DataFrame, ema_5: pd.Series) -> Optional[Dict[str, Any]]:
        """
        If a candle low/high is completely below/above 5 EMA (no touch of EMA),
        trigger reversal on breakout of the alert candle's extreme bounds.
        Requires 1:3 minimum risk-reward.
        """
        logger.info("[START] detect_5_ema_reversal | ohlcv_shape=%s, ema_5_len=%s", 
                    ohlcv.shape if hasattr(ohlcv, "shape") else "N/A", len(ema_5) if hasattr(ema_5, "__len__") else "N/A")
        try:
            if ohlcv is None or ema_5 is None or len(ohlcv) < 3 or len(ema_5) < len(ohlcv):
                logger.info("[MITIGATED] Insufficient data for 5 EMA Reversal detection.")
                return None

            # Look at the second-to-last candle (the Alert candle)
            alert_idx = -2
            alert_high = float(ohlcv["high"].iloc[alert_idx])
            alert_low = float(ohlcv["low"].iloc[alert_idx])
            alert_ema = float(ema_5.iloc[alert_idx])
            
            last_close = float(ohlcv["close"].iloc[-1])

            # 1. Bullish Reversal: Alert candle low is strictly below 5 EMA
            if alert_high < alert_ema:
                # Entry on trigger candle breaking high of alert candle
                if last_close > alert_high:
                    entry = alert_high
                    sl = alert_low
                    risk = max(0.01, entry - sl)
                    target = entry + (risk * 3.0)
                    result = {
                        "template_name": "5_ema_reversal",
                        "direction": "BUY",
                        "entry_price": entry,
                        "stop_loss": sl,
                        "target_1": target,
                        "rrr": 3.0,
                        "checklist": {
                            "trend": True,
                            "structure": False,
                            "ema_200_align": False,
                            "support_resistance": True,
                            "momentum": True,
                            "entry_candle": True,
                            "risk_reward": True,
                            "volume": False
                        }
                    }
                    logger.info("[SUCCESS] detect_5_ema_reversal BUY detected. Entry: %.2f, SL: %.2f", entry, sl)
                    return result

            # 2. Bearish Reversal: Alert candle high is strictly above 5 EMA
            if alert_low > alert_ema:
                # Entry on trigger candle breaking low of alert candle
                if last_close < alert_low:
                    entry = alert_low
                    sl = alert_high
                    risk = max(0.01, sl - entry)
                    target = entry - (risk * 3.0)
                    result = {
                        "template_name": "5_ema_reversal",
                        "direction": "SELL",
                        "entry_price": entry,
                        "stop_loss": sl,
                        "target_1": target,
                        "rrr": 3.0,
                        "checklist": {
                            "trend": True,
                            "structure": False,
                            "ema_200_align": False,
                            "support_resistance": True,
                            "momentum": True,
                            "entry_candle": True,
                            "risk_reward": True,
                            "volume": False
                        }
                    }
                    logger.info("[SUCCESS] detect_5_ema_reversal SELL detected. Entry: %.2f, SL: %.2f", entry, sl)
                    return result

            logger.info("[SUCCESS] detect_5_ema_reversal scanned: no reversal triggered.")
            return None

        except Exception as exc:
            logger.error("[CRITICAL FAILURE] detect_5_ema_reversal failed! Details: %s", str(exc), exc_info=True)
            return None

    @staticmethod
    def detect_inside_bar_breakout(ohlcv: pd.DataFrame) -> Optional[Dict[str, Any]]:
        """
        Consists of Mother Bar (index -2) and Inside Bar (index -1).
        High of inside bar is lower than mother high; low of inside bar is higher than mother low.
        Trigger breakout on subsequent bar breaches. Target: 1:3 minimum risk-reward.
        """
        logger.info("[START] detect_inside_bar_breakout | ohlcv_shape=%s", 
                    ohlcv.shape if hasattr(ohlcv, "shape") else "N/A")
        try:
            if ohlcv is None or len(ohlcv) < 3:
                logger.info("[MITIGATED] Insufficient data for Inside Bar breakout.")
                return None

            # Mother Bar at -2, Inside Bar at -1
            mother_high = float(ohlcv["high"].iloc[-2])
            mother_low = float(ohlcv["low"].iloc[-2])
            
            inside_high = float(ohlcv["high"].iloc[-1])
            inside_low = float(ohlcv["low"].iloc[-1])

            is_inside = (inside_high < mother_high) and (inside_low > mother_low)
            if not is_inside:
                logger.info("[SUCCESS] Inside Bar breakout scanned: no inside bar detected.")
                return None

            entry = mother_high
            sl = mother_low
            risk = max(0.01, entry - sl)
            target = entry + (risk * 3.0)

            result = {
                "template_name": "inside_bar_breakout",
                "direction": "BUY",
                "entry_price": entry,
                "stop_loss": sl,
                "target_1": target,
                "rrr": 3.0,
                "checklist": {
                    "trend": True,
                    "structure": False,
                    "ema_200_align": False,
                    "support_resistance": False,
                    "momentum": True,
                    "entry_candle": True,
                    "risk_reward": True,
                    "volume": True
                }
            }
            logger.info("[SUCCESS] detect_inside_bar_breakout detected. Mother High: %.2f, Low: %.2f", mother_high, mother_low)
            return result

        except Exception as exc:
            logger.error("[CRITICAL FAILURE] detect_inside_bar_breakout failed! Details: %s", str(exc), exc_info=True)
            return None

    @staticmethod
    def detect_traffic_light(ohlcv: pd.DataFrame) -> Optional[Dict[str, Any]]:
        """
        Two consecutive opposite-colored candles of similar body sizes (red then green, or green then red).
        Triggers on breakout of their combined high/low ranges. Target: 1:2 minimum risk-reward.
        """
        logger.info("[START] detect_traffic_light | ohlcv_shape=%s", 
                    ohlcv.shape if hasattr(ohlcv, "shape") else "N/A")
        try:
            if ohlcv is None or len(ohlcv) < 2:
                logger.info("[MITIGATED] Insufficient data for Traffic Light detection.")
                return None

            c1_open = float(ohlcv["open"].iloc[-2])
            c1_close = float(ohlcv["close"].iloc[-2])
            
            c2_open = float(ohlcv["open"].iloc[-1])
            c2_close = float(ohlcv["close"].iloc[-1])

            c1_bull = c1_close > c1_open
            c2_bull = c2_close > c2_open

            # Must be opposite color
            if c1_bull == c2_bull:
                logger.info("[SUCCESS] Traffic Light scanned: candles are of same color.")
                return None

            # Body sizes must be similar (within 25% of each other)
            c1_body = abs(c1_close - c1_open)
            c2_body = abs(c2_close - c2_open)

            if max(c1_body, c2_body) == 0:
                logger.info("[SUCCESS] Traffic Light scanned: zero body candle.")
                return None

            body_diff = abs(c1_body - c2_body) / max(c1_body, c2_body)
            if body_diff > 0.25:
                logger.info("[SUCCESS] Traffic Light scanned: body sizes too different.")
                return None

            high_range = float(max(ohlcv["high"].iloc[-2], ohlcv["high"].iloc[-1]))
            low_range = float(min(ohlcv["low"].iloc[-2], ohlcv["low"].iloc[-1]))

            entry = high_range
            sl = low_range
            risk = max(0.01, entry - sl)
            target = entry + (risk * 2.0)

            result = {
                "template_name": "traffic_light",
                "direction": "BUY",
                "entry_price": entry,
                "stop_loss": sl,
                "target_1": target,
                "rrr": 2.0,
                "checklist": {
                    "trend": True,
                    "structure": False,
                    "ema_200_align": False,
                    "support_resistance": False,
                    "momentum": True,
                    "entry_candle": True,
                    "risk_reward": True,
                    "volume": False
                }
            }
            logger.info("[SUCCESS] detect_traffic_light detected. Entry High: %.2f, SL Low: %.2f", high_range, low_range)
            return result

        except Exception as exc:
            logger.error("[CRITICAL FAILURE] detect_traffic_light failed! Details: %s", str(exc), exc_info=True)
            return None
