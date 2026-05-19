"""
Yahoo Finance / yfinance data client.

Used for US equities, Indian equities via Yahoo suffixes, indices, and
crypto fallback symbols such as BTC-USD. This is a research data source;
all downstream ingestion should still audit provider lineage and validate
the resulting OHLCV bars.
"""

from __future__ import annotations

import logging
from datetime import date

import pandas as pd
import yfinance as yf

from config.settings import get_settings
from market_ai.data.sources.rate_limit_manager import get_rate_manager

logger = logging.getLogger(__name__)
settings = get_settings()
_rate = get_rate_manager()


class YahooClient:
    """Thin wrapper around yfinance with rate limiting and audit metadata."""

    SOURCE_NAME = "yfinance"
    _INTERVAL_MAP = {
        "1w": "1wk",
        "1M": "1mo",
    }

    def fetch_ohlcv(
        self,
        yahoo_symbol: str,
        start: date | str,
        end: date | str,
        interval: str = "1d",
    ) -> pd.DataFrame:
        """
        Fetch OHLCV bars for a Yahoo Finance symbol.

        The application uses canonical intervals (1d, 1w, 1M). yfinance
        uses 1wk and 1mo for weekly/monthly, so those are mapped here.
        """
        if not yahoo_symbol:
            return pd.DataFrame()

        yf_interval = self._INTERVAL_MAP.get(interval, interval)
        _rate.wait_if_needed(self.SOURCE_NAME)
        logger.info("yfinance fetch: %s  %s -> %s  [%s]", yahoo_symbol, start, end, yf_interval)

        try:
            ticker = yf.Ticker(yahoo_symbol)
            df = ticker.history(
                start=str(start),
                end=str(end),
                interval=yf_interval,
                auto_adjust=True,
                actions=False,
            )
        except Exception as exc:
            logger.error("yfinance error for %s: %s", yahoo_symbol, exc)
            raise

        if df.empty:
            logger.warning("yfinance returned no data for %s", yahoo_symbol)
            return pd.DataFrame()

        df = df.rename(columns=str.lower)
        df.index = pd.to_datetime(df.index, utc=True)
        if interval in {"1d", "1w", "1M"}:
            df.index = df.index.normalize()
        df.index.name = "time"

        df = df[["open", "high", "low", "close", "volume"]].copy()
        df = df.dropna(subset=["close"])

        return df

    def fetch_info(self, yahoo_symbol: str) -> dict:
        """Return the Ticker.info dict for fundamental metadata."""
        _rate.wait_if_needed(self.SOURCE_NAME)
        try:
            return yf.Ticker(yahoo_symbol).info or {}
        except Exception as exc:
            logger.warning("yfinance info failed for %s: %s", yahoo_symbol, exc)
            return {}
