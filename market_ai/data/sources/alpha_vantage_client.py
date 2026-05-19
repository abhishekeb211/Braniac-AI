"""
Alpha Vantage OHLCV client.

Optional fallback source. It is disabled unless ALPHA_VANTAGE_API_KEY is
configured, so local/test environments do not make accidental network calls.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Any

import pandas as pd
import requests

from config.settings import get_settings
from market_ai.data.sources.rate_limit_manager import get_rate_manager

logger = logging.getLogger(__name__)
settings = get_settings()
_rate = get_rate_manager()

_BASE_URL = "https://www.alphavantage.co/query"
_INTRADAY_MAP = {
    "1m": "1min",
    "5m": "5min",
    "15m": "15min",
    "30m": "30min",
    "1h": "60min",
}


class AlphaVantageClient:
    """Fetch OHLCV bars from Alpha Vantage when an API key is available."""

    SOURCE_NAME = "alpha_vantage"

    def is_available(self) -> bool:
        return bool(settings.alpha_vantage_api_key)

    def fetch_ohlcv(
        self,
        symbol: str,
        start: date | str,
        end: date | str,
        interval: str = "1d",
    ) -> pd.DataFrame:
        if not self.is_available():
            logger.info("Alpha Vantage API key not configured; client disabled.")
            return pd.DataFrame()

        _rate.wait_if_needed(self.SOURCE_NAME)
        params = self._build_params(symbol, interval)
        if not params:
            logger.info("Alpha Vantage interval %s is unsupported for %s", interval, symbol)
            return pd.DataFrame()

        logger.info("Alpha Vantage fetch: %s  %s -> %s  [%s]", symbol, start, end, interval)

        try:
            resp = requests.get(_BASE_URL, params=params, timeout=30)
            resp.raise_for_status()
            payload: dict[str, Any] = resp.json()
        except Exception as exc:
            logger.warning("Alpha Vantage request failed for %s: %s", symbol, exc)
            return pd.DataFrame()

        series_key = self._series_key(payload)
        if not series_key:
            note = payload.get("Note") or payload.get("Information") or payload.get("Error Message")
            if note:
                logger.warning("Alpha Vantage response for %s: %s", symbol, note)
            return pd.DataFrame()

        rows = []
        for ts, values in payload[series_key].items():
            close_key = "5. adjusted close" if "5. adjusted close" in values else "4. close"
            volume_key = "6. volume" if "6. volume" in values else "5. volume"
            rows.append(
                {
                    "time": ts,
                    "open": values.get("1. open"),
                    "high": values.get("2. high"),
                    "low": values.get("3. low"),
                    "close": values.get(close_key),
                    "volume": values.get(volume_key),
                }
            )

        if not rows:
            return pd.DataFrame()

        df = pd.DataFrame(rows)
        df["time"] = pd.to_datetime(df["time"], utc=True)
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

        start_ts = pd.Timestamp(start, tz="UTC")
        end_ts = pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)
        df = df[(df.index >= start_ts) & (df.index < end_ts)]
        return df.dropna(subset=["close"])

    def _build_params(self, symbol: str, interval: str) -> dict[str, str] | None:
        common = {
            "symbol": symbol,
            "apikey": settings.alpha_vantage_api_key,
            "datatype": "json",
            "outputsize": "full",
        }
        if interval == "1d":
            return {"function": "TIME_SERIES_DAILY_ADJUSTED", **common}
        if interval == "1w":
            return {"function": "TIME_SERIES_WEEKLY_ADJUSTED", **common}
        if interval == "1M":
            return {"function": "TIME_SERIES_MONTHLY_ADJUSTED", **common}
        if interval in _INTRADAY_MAP:
            return {
                "function": "TIME_SERIES_INTRADAY",
                "interval": _INTRADAY_MAP[interval],
                **common,
            }
        return None

    @staticmethod
    def _series_key(payload: dict[str, Any]) -> str | None:
        for key in payload:
            if key.startswith("Time Series"):
                return key
            if key in {"Weekly Adjusted Time Series", "Monthly Adjusted Time Series"}:
                return key
        return None
