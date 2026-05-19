"""
Twelve Data OHLCV client.

Optional source for US equities and crypto candles. The client is disabled
unless TWELVEDATA_API_KEY is configured.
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

_BASE_URL = "https://api.twelvedata.com/time_series"
_INTERVAL_MAP = {
    "1m": "1min",
    "5m": "5min",
    "15m": "15min",
    "1h": "1h",
    "1d": "1day",
    "1w": "1week",
    "1M": "1month",
}


class TwelveDataClient:
    SOURCE_NAME = "twelvedata"

    def is_available(self) -> bool:
        return bool(settings.twelvedata_api_key)

    def fetch_ohlcv(
        self,
        symbol: str,
        start: date | str,
        end: date | str,
        interval: str = "1d",
    ) -> pd.DataFrame:
        if not self.is_available():
            logger.info("TwelveData API key not configured; client disabled.")
            return pd.DataFrame()

        mapped_interval = _INTERVAL_MAP.get(interval)
        if mapped_interval is None:
            logger.info("TwelveData interval %s unsupported for %s", interval, symbol)
            return pd.DataFrame()

        _rate.wait_if_needed(self.SOURCE_NAME)
        try:
            resp = requests.get(
                _BASE_URL,
                params={
                    "symbol": symbol,
                    "interval": mapped_interval,
                    "start_date": str(start),
                    "end_date": str(end),
                    "outputsize": 5000,
                    "apikey": settings.twelvedata_api_key,
                },
                timeout=30,
            )
            resp.raise_for_status()
            payload = resp.json()
        except Exception as exc:
            logger.warning("TwelveData request failed for %s: %s", symbol, exc)
            return pd.DataFrame()

        rows = payload.get("values") or []
        if not rows:
            return pd.DataFrame()

        df = pd.DataFrame(rows)
        required = {"datetime", "open", "high", "low", "close", "volume"}
        if not required.issubset(df.columns):
            return pd.DataFrame()

        df = df.rename(columns={"datetime": "time"})
        df["time"] = pd.to_datetime(df["time"], utc=True)
        if interval in {"1d", "1w", "1M"}:
            df["time"] = df["time"].dt.normalize()
        df = df.set_index("time").sort_index()
        df = df[["open", "high", "low", "close", "volume"]].apply(pd.to_numeric, errors="coerce")
        df.index.name = "time"
        return df.dropna(subset=["close"])
