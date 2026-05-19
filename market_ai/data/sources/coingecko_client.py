"""
CoinGecko metadata client.

Used for:
  - Coin metadata (name, symbol, description, categories)
  - Market cap rank and circulating supply
  - BTC dominance percentage
  - Spot prices and 24h change (enrichment, not primary OHLCV)

Free public API: ~10-15 calls/minute.
Pro API key (COINGECKO_API_KEY) raises the limit significantly.
"""

from __future__ import annotations

import logging
from typing import Optional

import requests

from market_ai.data.sources.rate_limit_manager import get_rate_manager
from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
_rate = get_rate_manager()

_BASE_URL = "https://api.coingecko.com/api/v3"
_PRO_BASE_URL = "https://pro-api.coingecko.com/api/v3"


class CoinGeckoClient:
    """CoinGecko market metadata client with rate-limit awareness."""

    SOURCE_NAME = "coingecko"

    def __init__(self) -> None:
        self._api_key = settings.coingecko_api_key
        self._base = _PRO_BASE_URL if self._api_key else _BASE_URL

    def _get(self, path: str, params: dict | None = None) -> dict | list:
        _rate.wait_if_needed(self.SOURCE_NAME)
        headers = {}
        if self._api_key:
            headers["x-cg-pro-api-key"] = self._api_key
        url = f"{self._base}{path}"
        try:
            resp = requests.get(
                url,
                params=params,
                headers=headers,
                timeout=15,
            )
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as exc:
            logger.warning("CoinGecko request failed [%s]: %s", path, exc)
            return {}

    def get_coin_info(self, coingecko_id: str) -> dict:
        """
        Fetch coin metadata including market cap, rank, supply, categories.

        Parameters
        ----------
        coingecko_id : str  e.g. "bitcoin", "ethereum"
        """
        data = self._get(
            f"/coins/{coingecko_id}",
            params={
                "localization": "false",
                "tickers": "false",
                "market_data": "true",
                "community_data": "false",
                "developer_data": "false",
            },
        )
        if not isinstance(data, dict):
            return {}
        return data

    def get_global_market(self) -> dict:
        """
        Fetch global crypto market data including BTC dominance.

        Returns a dict with keys like: total_market_cap, btc_dominance,
        active_cryptocurrencies, market_cap_change_percentage_24h_usd.
        """
        data = self._get("/global")
        if isinstance(data, dict):
            return data.get("data", {})
        return {}

    def get_simple_price(self, coingecko_ids: list[str], vs_currency: str = "usd") -> dict:
        """
        Fetch simple spot prices for a list of coin IDs.

        Returns
        -------
        dict  {coingecko_id: {"usd": price, "usd_24h_change": pct_change}}
        """
        ids_str = ",".join(coingecko_ids)
        return self._get(
            "/simple/price",
            params={
                "ids": ids_str,
                "vs_currencies": vs_currency,
                "include_24hr_change": "true",
                "include_market_cap": "true",
            },
        )  # type: ignore[return-value]
