"""
Market Context Agent — provides macro/index context for crypto and India markets.

Called by services/api/routers/reasoning.py:
  - POST /reasoning/crypto/market-state  → get_crypto_context()
  - POST /reasoning/india/market-state   → get_india_context()
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from market_ai.db.models import OhlcvBar, Asset

logger = logging.getLogger(__name__)


class MarketContextAgent:
    """Provides market state context for crypto and India markets."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_crypto_context(self) -> dict:
        """
        Return aggregate crypto market context:
          - BTC 1d/7d return
          - BTC dominance (from CoinGecko if available)
          - Market state: BULL / BEAR / NEUTRAL
        """
        btc_returns = await self._get_recent_returns("CRYPTO_BTC_USDT", days=7)

        btc_dominance: Optional[float] = None
        try:
            from market_ai.data.sources.coingecko_client import CoinGeckoClient
            cg = CoinGeckoClient()
            global_data = await cg.get_global_market()
            btc_dominance = global_data.get("btc_dominance")
        except Exception as exc:
            logger.debug("CoinGecko unavailable: %s", exc)

        state = self._classify_trend(btc_returns.get("return_1d"), btc_returns.get("return_7d"))

        return {
            "market": "crypto",
            "btc_return_1d": btc_returns.get("return_1d"),
            "btc_return_7d": btc_returns.get("return_7d"),
            "btc_dominance": btc_dominance,
            "market_state": state,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def get_india_context(self) -> dict:
        """
        Return India market context:
          - NIFTY 50 1d/5d return
          - SENSEX 1d return
          - Market state: BULL / BEAR / NEUTRAL
        """
        nifty   = await self._get_recent_returns("INDIA_IDX_NIFTY50", days=5)
        sensex  = await self._get_recent_returns("INDIA_IDX_SENSEX",  days=5)
        banknifty = await self._get_recent_returns("INDIA_IDX_NIFTYBNK", days=5)

        state = self._classify_trend(nifty.get("return_1d"), nifty.get("return_5d"))

        return {
            "market": "india",
            "nifty_return_1d": nifty.get("return_1d"),
            "nifty_return_5d": nifty.get("return_5d"),
            "sensex_return_1d": sensex.get("return_1d"),
            "banknifty_return_1d": banknifty.get("return_1d"),
            "market_state": state,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _get_recent_returns(self, internal_symbol: str, days: int = 7) -> dict:
        """Load recent close prices and compute returns."""
        result = await self.db.execute(
            select(Asset).where(Asset.internal_symbol == internal_symbol)
        )
        asset = result.scalar_one_or_none()
        if asset is None:
            return {}

        bars_result = await self.db.execute(
            select(OhlcvBar)
            .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == "1d")
            .order_by(OhlcvBar.time.desc())
            .limit(days + 1)
        )
        bars = list(reversed(bars_result.scalars().all()))
        if len(bars) < 2:
            return {}

        closes = [float(b.close) for b in bars if b.close is not None]
        if len(closes) < 2:
            return {}

        return_1d = (closes[-1] - closes[-2]) / closes[-2] if len(closes) >= 2 else None
        return_5d = (closes[-1] - closes[0]) / closes[0] if len(closes) >= 6 else None
        return_7d = (closes[-1] - closes[0]) / closes[0] if len(closes) >= 8 else None

        return {
            "return_1d": return_1d,
            "return_5d": return_5d,
            "return_7d": return_7d,
        }

    @staticmethod
    def _classify_trend(return_1d: Optional[float], return_multi: Optional[float]) -> str:
        """Simple trend classifier."""
        if return_1d is None:
            return "UNKNOWN"
        if return_1d > 0.01 and (return_multi is None or return_multi > 0):
            return "BULL"
        if return_1d < -0.01 and (return_multi is None or return_multi < 0):
            return "BEAR"
        return "NEUTRAL"
