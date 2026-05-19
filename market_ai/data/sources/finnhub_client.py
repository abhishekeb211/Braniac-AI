"""
Finnhub OHLCV client.

Optional source for US equities and crypto candles. The client is disabled
unless FINNHUB_API_KEY is configured.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone

import pandas as pd
import requests

from config.settings import get_settings
from market_ai.data.sources.rate_limit_manager import get_rate_manager

logger = logging.getLogger(__name__)
settings = get_settings()
_rate = get_rate_manager()

_BASE_URL = "https://finnhub.io/api/v1/stock/candle"
_RESOLUTION_MAP = {
    "1m": "1",
    "5m": "5",
    "15m": "15",
    "1h": "60",
    "1d": "D",
    "1w": "W",
    "1M": "M",
}


class FinnhubClient:
    SOURCE_NAME = "finnhub"

    def is_available(self) -> bool:
        return bool(settings.finnhub_api_key)

    def fetch_ohlcv(
        self,
        symbol: str,
        start: date | str,
        end: date | str,
        interval: str = "1d",
    ) -> pd.DataFrame:
        if not self.is_available():
            logger.info("Finnhub API key not configured; client disabled.")
            return pd.DataFrame()

        resolution = _RESOLUTION_MAP.get(interval)
        if resolution is None:
            logger.info("Finnhub interval %s unsupported for %s", interval, symbol)
            return pd.DataFrame()

        start_ts = int(pd.Timestamp(start, tz="UTC").timestamp())
        end_ts = int((pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)).timestamp())

        _rate.wait_if_needed(self.SOURCE_NAME)
        try:
            resp = requests.get(
                _BASE_URL,
                params={
                    "symbol": symbol,
                    "resolution": resolution,
                    "from": start_ts,
                    "to": end_ts,
                    "token": settings.finnhub_api_key,
                },
                timeout=30,
            )
            resp.raise_for_status()
            payload = resp.json()
        except Exception as exc:
            logger.warning("Finnhub request failed for %s: %s", symbol, exc)
            return pd.DataFrame()

        if payload.get("s") != "ok":
            return pd.DataFrame()

        df = pd.DataFrame(
            {
                "time": payload.get("t", []),
                "open": payload.get("o", []),
                "high": payload.get("h", []),
                "low": payload.get("l", []),
                "close": payload.get("c", []),
                "volume": payload.get("v", []),
            }
        )
        if df.empty:
            return pd.DataFrame()

        df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
        if interval in {"1d", "1w", "1M"}:
            df["time"] = df["time"].dt.normalize()
        df = df.set_index("time").sort_index()
        df = df.astype(
            {
                "open": "float64",
                "high": "float64",
                "low": "float64",
                "close": "float64",
                "volume": "float64",
            }
        )
        df.index.name = "time"
        return df.dropna(subset=["close"])
