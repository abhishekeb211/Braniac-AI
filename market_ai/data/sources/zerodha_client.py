"""
Zerodha Kite Connect client stub.

Optional — Kite Connect historical data API is a paid subscription.
Set in .env:
  ZERODHA_API_KEY=
  ZERODHA_API_SECRET=
  ZERODHA_ACCESS_TOKEN=   (generated after OAuth login)

All methods return empty results with a warning when credentials are absent.
"""

from __future__ import annotations

import logging
from datetime import date

import pandas as pd

from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class ZerodhaClient:
    """Kite Connect client for Zerodha historical and market data."""

    SOURCE_NAME = "zerodha"

    def __init__(self) -> None:
        self._available = bool(
            settings.zerodha_api_key
            and settings.zerodha_api_secret
            and settings.zerodha_access_token
        )
        if not self._available:
            logger.info("Zerodha Kite Connect credentials not configured — client disabled.")

    def is_available(self) -> bool:
        return self._available

    def fetch_ohlcv(
        self,
        instrument_token: int,
        start: date,
        end: date,
        interval: str = "day",
    ) -> pd.DataFrame:
        """
        Fetch historical OHLCV candles via Kite Connect.

        Parameters
        ----------
        instrument_token : int   Zerodha instrument token
        start, end       : date
        interval         : str  "minute", "day", "3minute", "5minute", "10minute",
                                "15minute", "30minute", "60minute"
        """
        if not self._available:
            logger.warning("ZerodhaClient.fetch_ohlcv called but client is disabled.")
            return pd.DataFrame()

        try:
            from kiteconnect import KiteConnect  # type: ignore

            kite = KiteConnect(api_key=settings.zerodha_api_key)
            kite.set_access_token(settings.zerodha_access_token)

            records = kite.historical_data(
                instrument_token,
                from_date=start,
                to_date=end,
                interval=interval,
            )
            if not records:
                return pd.DataFrame()

            df = pd.DataFrame(records)
            df = df.rename(columns={"date": "time"})
            df["time"] = pd.to_datetime(df["time"], utc=True)
            df = df.set_index("time")[["open", "high", "low", "close", "volume"]]
            return df

        except ImportError:
            logger.error(
                "kiteconnect package not installed. Run: pip install kiteconnect"
            )
            return pd.DataFrame()
        except Exception as exc:
            logger.error("Zerodha Kite Connect error for token %s: %s", instrument_token, exc)
            return pd.DataFrame()
