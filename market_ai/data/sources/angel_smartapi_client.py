"""
Angel One SmartAPI client stub.

Optional Indian broker-backed API.
Requires an Angel One brokerage account and an app registered at
https://smartapi.angelbroking.com/

Set in .env:
  ANGEL_CLIENT_ID=
  ANGEL_API_KEY=
  ANGEL_TOTP_SECRET=
  ANGEL_MPIN=

If credentials are not set, all methods return empty results with a warning.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Optional

import pandas as pd

from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class AngelSmartAPIClient:
    """SmartAPI client for Angel One Indian broker data."""

    SOURCE_NAME = "angel_smartapi"

    def __init__(self) -> None:
        self._available = bool(
            settings.angel_client_id
            and settings.angel_api_key
            and settings.angel_totp_secret
            and settings.angel_mpin
        )
        if not self._available:
            logger.info("Angel One SmartAPI credentials not configured — client disabled.")

    def is_available(self) -> bool:
        return self._available

    def fetch_ohlcv(
        self,
        symbol_token: str,
        exchange: str,
        start: date,
        end: date,
        interval: str = "ONE_DAY",
    ) -> pd.DataFrame:
        """
        Fetch historical OHLCV candles via SmartAPI.

        Parameters
        ----------
        symbol_token : str   Angel One token ID for the instrument
        exchange     : str   "NSE" or "BSE"
        start, end   : date
        interval     : str   SmartAPI interval: ONE_MINUTE, FIVE_MINUTE, ONE_DAY, etc.
        """
        if not self._available:
            logger.warning("AngelSmartAPIClient.fetch_ohlcv called but client is disabled.")
            return pd.DataFrame()

        try:
            # SmartConnect import only attempted when credentials are present
            from SmartApi import SmartConnect  # type: ignore
            import pyotp  # type: ignore

            obj = SmartConnect(api_key=settings.angel_api_key)
            totp = pyotp.TOTP(settings.angel_totp_secret).now()
            obj.generateSession(settings.angel_client_id, settings.angel_mpin, totp)

            params = {
                "exchange": exchange,
                "symboltoken": symbol_token,
                "interval": interval,
                "fromdate": start.strftime("%Y-%m-%d 09:00"),
                "todate": end.strftime("%Y-%m-%d 15:30"),
            }
            resp = obj.getCandleData(params)
            data = resp.get("data", [])
            if not data:
                return pd.DataFrame()

            df = pd.DataFrame(data, columns=["time", "open", "high", "low", "close", "volume"])
            df["time"] = pd.to_datetime(df["time"], utc=True)
            df = df.set_index("time")
            return df

        except ImportError:
            logger.error(
                "SmartApi or pyotp package not installed. "
                "Run: pip install smartapi-python pyotp"
            )
            return pd.DataFrame()
        except Exception as exc:
            logger.error("AngelSmartAPI error for %s: %s", symbol_token, exc)
            return pd.DataFrame()
