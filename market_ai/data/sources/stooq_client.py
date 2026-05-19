"""
Stooq OHLCV client.

Used as a public daily-bar fallback for US equities and ETFs when Yahoo
Finance returns no data or errors. The implementation imports
pandas-datareader lazily so environments without that optional dependency
can still boot the app.
"""

from __future__ import annotations

import logging
from datetime import date

import pandas as pd

from market_ai.data.sources.rate_limit_manager import get_rate_manager

logger = logging.getLogger(__name__)
_rate = get_rate_manager()


class StooqClient:
    """Fetch daily OHLCV bars from Stooq via pandas-datareader."""

    SOURCE_NAME = "stooq"

    def fetch_ohlcv(
        self,
        stooq_symbol: str,
        start: date | str,
        end: date | str,
        interval: str = "1d",
    ) -> pd.DataFrame:
        if interval not in {"1d", "1w", "1M"}:
            logger.info("Stooq does not support interval=%s for %s", interval, stooq_symbol)
            return pd.DataFrame()

        _rate.wait_if_needed(self.SOURCE_NAME)
        logger.info("Stooq fetch: %s  %s -> %s  [%s]", stooq_symbol, start, end, interval)

        try:
            from pandas_datareader import data as pdr_data

            df = pdr_data.DataReader(stooq_symbol, "stooq", start=start, end=end)
        except Exception as exc:
            logger.warning("Stooq fetch failed for %s: %s", stooq_symbol, exc)
            return pd.DataFrame()

        if df.empty:
            logger.warning("Stooq returned no data for %s", stooq_symbol)
            return pd.DataFrame()

        df = df.rename(columns=str.lower).sort_index()
        df.index = pd.to_datetime(df.index, utc=True).normalize()
        df.index.name = "time"
        df = df[["open", "high", "low", "close", "volume"]].copy()
        df = df.dropna(subset=["close"])

        if interval in {"1w", "1M"}:
            rule = "W-FRI" if interval == "1w" else "ME"
            df = (
                df.resample(rule)
                .agg(
                    {
                        "open": "first",
                        "high": "max",
                        "low": "min",
                        "close": "last",
                        "volume": "sum",
                    }
                )
                .dropna(subset=["close"])
            )

        return df
