"""
EODHD OHLCV client.

Optional source for US equities. The client is disabled unless
EODHD_API_KEY is configured.
"""

from __future__ import annotations

import logging
from datetime import date

import pandas as pd
import requests

from config.settings import get_settings
from market_ai.data.sources.rate_limit_manager import get_rate_manager

logger = logging.getLogger(__name__)
settings = get_settings()
_rate = get_rate_manager()

_BASE_URL = "https://eodhd.com/api/eod/{symbol}"
_PERIOD_MAP = {
    "1d": "d",
    "1w": "w",
    "1M": "m",
}


class EodhdClient:
    SOURCE_NAME = "eodhd"

    def is_available(self) -> bool:
        return bool(settings.eodhd_api_key)

    def fetch_ohlcv(
        self,
        symbol: str,
        start: date | str,
        end: date | str,
        interval: str = "1d",
    ) -> pd.DataFrame:
        if not self.is_available():
            logger.info("EODHD API key not configured; client disabled.")
            return pd.DataFrame()

        period = _PERIOD_MAP.get(interval)
        if period is None:
            logger.info("EODHD interval %s unsupported for %s", interval, symbol)
            return pd.DataFrame()

        _rate.wait_if_needed(self.SOURCE_NAME)
        try:
            resp = requests.get(
                _BASE_URL.format(symbol=symbol.upper()),
                params={
                    "from": str(start),
                    "to": str(end),
                    "period": period,
                    "fmt": "json",
                    "api_token": settings.eodhd_api_key,
                },
                timeout=30,
            )
            resp.raise_for_status()
            rows = resp.json()
        except Exception as exc:
            logger.warning("EODHD request failed for %s: %s", symbol, exc)
            return pd.DataFrame()

        if not rows:
            return pd.DataFrame()

        df = pd.DataFrame(rows)
        required = {"date", "open", "high", "low", "close", "volume"}
        if not required.issubset(df.columns):
            return pd.DataFrame()

        df = df.rename(columns={"date": "time"})
        df["time"] = pd.to_datetime(df["time"], utc=True)
        if interval in {"1d", "1w", "1M"}:
            df["time"] = df["time"].dt.normalize()
        df = df.set_index("time").sort_index()
        df = df[["open", "high", "low", "close", "volume"]].apply(pd.to_numeric, errors="coerce")
        df.index.name = "time"
        return df.dropna(subset=["close"])
