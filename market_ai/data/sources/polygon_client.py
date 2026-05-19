"""
Polygon OHLCV client.

Optional source for US equities. The client is disabled unless
POLYGON_API_KEY is configured.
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

_BASE_URL = "https://api.polygon.io/v2/aggs/ticker/{symbol}/range/1/{timespan}/{start}/{end}"
_TIMESPAN_MAP = {
    "1d": "day",
    "1w": "week",
    "1M": "month",
}


class PolygonClient:
    SOURCE_NAME = "polygon"

    def is_available(self) -> bool:
        return bool(settings.polygon_api_key)

    def fetch_ohlcv(
        self,
        symbol: str,
        start: date | str,
        end: date | str,
        interval: str = "1d",
    ) -> pd.DataFrame:
        if not self.is_available():
            logger.info("Polygon API key not configured; client disabled.")
            return pd.DataFrame()

        timespan = _TIMESPAN_MAP.get(interval)
        if timespan is None:
            logger.info("Polygon interval %s unsupported for %s", interval, symbol)
            return pd.DataFrame()

        start_str = pd.Timestamp(start, tz="UTC").date().isoformat()
        end_str = pd.Timestamp(end, tz="UTC").date().isoformat()

        _rate.wait_if_needed(self.SOURCE_NAME)
        try:
            resp = requests.get(
                _BASE_URL.format(symbol=symbol.upper(), timespan=timespan, start=start_str, end=end_str),
                params={"adjusted": "true", "sort": "asc", "limit": 50000, "apiKey": settings.polygon_api_key},
                timeout=30,
            )
            resp.raise_for_status()
            payload = resp.json()
        except Exception as exc:
            logger.warning("Polygon request failed for %s: %s", symbol, exc)
            return pd.DataFrame()

        rows = payload.get("results") or []
        if not rows:
            return pd.DataFrame()

        df = pd.DataFrame(rows)
        required = {"t", "o", "h", "l", "c", "v"}
        if not required.issubset(df.columns):
            return pd.DataFrame()

        df = df.rename(columns={"t": "time", "o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})
        df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
        if interval in {"1d", "1w", "1M"}:
            df["time"] = df["time"].dt.normalize()
        df = df.set_index("time").sort_index()
        df = df[["open", "high", "low", "close", "volume"]].apply(pd.to_numeric, errors="coerce")
        df.index.name = "time"
        return df.dropna(subset=["close"])
