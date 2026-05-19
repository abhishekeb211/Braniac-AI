"""
CCXT crypto data client.

Primary exchange defaults to the configured exchange. Source routing can
instantiate this client with alternate exchanges to build a fallback chain.
The OHLCV fetcher paginates by timestamp so long on-demand ranges do not
silently return only the first exchange page.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

import ccxt
import pandas as pd

from config.settings import get_settings
from market_ai.data.sources.rate_limit_manager import get_rate_manager

logger = logging.getLogger(__name__)
settings = get_settings()
_rate = get_rate_manager()


def _exchange_class(exchange_id: str):
    aliases = {
        "binance": "binance",
        "kraken": "kraken",
        "coinbase": "coinbase",
        "coinbasepro": "coinbasepro",
    }
    ccxt_name = aliases.get(exchange_id.lower(), exchange_id.lower())
    return getattr(ccxt, ccxt_name, None)


class CcxtClient:
    """OHLCV and metadata client for crypto exchanges via CCXT."""

    SOURCE_NAME = "ccxt"

    def __init__(self, exchange_id: str | None = None) -> None:
        self.exchange_id = (exchange_id or settings.default_crypto_exchange).lower()
        self._exchange: Optional[ccxt.Exchange] = None

    def _get_exchange(self) -> ccxt.Exchange:
        if self._exchange is None:
            exchange_cls = _exchange_class(self.exchange_id)
            if exchange_cls is None:
                logger.warning("Unknown exchange %r; falling back to Binance", self.exchange_id)
                exchange_cls = ccxt.binance
                self.exchange_id = "binance"
            self._exchange = exchange_cls({"enableRateLimit": True})
        return self._exchange

    @property
    def _rate_key(self) -> str:
        return f"ccxt_{self.exchange_id}"

    def fetch_ohlcv(
        self,
        ccxt_symbol: str,
        timeframe: str = "1d",
        since: datetime | None = None,
        end: datetime | None = None,
        limit: int = 1000,
        max_pages: int = 100,
    ) -> pd.DataFrame:
        """
        Fetch OHLCV candles for a CCXT symbol.

        Parameters
        ----------
        ccxt_symbol : str
            e.g. BTC/USDT
        timeframe : str
            e.g. 1d, 1h, 5m
        since : datetime | None
            UTC start time. None means the most recent page.
        end : datetime | None
            UTC end bound for paginated historical fetches.
        limit : int
            Max candles per exchange call.
        max_pages : int
            Safety cap for paginated requests.
        """
        _rate.wait_if_needed(self._rate_key)
        exchange = self._get_exchange()

        since_ms: int | None = None
        if since is not None:
            since_ms = int(since.replace(tzinfo=timezone.utc).timestamp() * 1000)
        end_ms: int | None = None
        if end is not None:
            end_ms = int(end.replace(tzinfo=timezone.utc).timestamp() * 1000)

        logger.info(
            "CCXT fetch: %s  %s  exchange=%s  since=%s  end=%s  limit=%d",
            ccxt_symbol,
            timeframe,
            self.exchange_id,
            since,
            end,
            limit,
        )

        rows: list[list[float]] = []
        next_since = since_ms
        step_ms = int(exchange.parse_timeframe(timeframe) * 1000)

        for _ in range(max_pages):
            try:
                raw = exchange.fetch_ohlcv(
                    ccxt_symbol,
                    timeframe=timeframe,
                    since=next_since,
                    limit=limit,
                )
            except ccxt.NetworkError as exc:
                logger.error("CCXT network error for %s: %s", ccxt_symbol, exc)
                raise
            except ccxt.ExchangeError as exc:
                logger.error("CCXT exchange error for %s: %s", ccxt_symbol, exc)
                raise

            if not raw:
                break

            if end_ms is not None:
                raw = [bar for bar in raw if int(bar[0]) <= end_ms]

            if rows and raw and int(raw[-1][0]) <= int(rows[-1][0]):
                break

            rows.extend(raw)

            last_ts = int(raw[-1][0])
            if end_ms is None or last_ts >= end_ms:
                break

            next_since = last_ts + step_ms
            if len(raw) < limit:
                break

        if not rows:
            logger.warning("CCXT returned no data for %s", ccxt_symbol)
            return pd.DataFrame()

        df = pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close", "volume"])
        df = df.drop_duplicates(subset=["timestamp"]).sort_values("timestamp")
        df["time"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
        df = df.set_index("time").drop(columns=["timestamp"])
        df = df.dropna(subset=["close"])

        return df

    def fetch_ticker(self, ccxt_symbol: str) -> dict:
        """Return the current ticker dict (last price, bid, ask, volume)."""
        _rate.wait_if_needed(self._rate_key)
        exchange = self._get_exchange()
        try:
            return exchange.fetch_ticker(ccxt_symbol) or {}
        except Exception as exc:
            logger.warning("CCXT ticker fetch failed for %s: %s", ccxt_symbol, exc)
            return {}
