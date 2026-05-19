"""
MVP asset definitions — US equities, Indian equities, Indian indices, crypto.

Each record maps to a row in the `assets` table.
`internal_symbol` is the canonical key used throughout the system.
"""

from __future__ import annotations

from typing import TypedDict


class AssetRecord(TypedDict, total=False):
    internal_symbol: str
    display_symbol: str
    asset_type: str
    exchange: str
    currency: str
    country: str
    yahoo_symbol: str
    ccxt_symbol: str
    coingecko_id: str
    isin: str
    lot_size: int
    tick_size: float
    expiry: str
    strike_price: float
    option_type: str
    sector: str
    index_membership: str
    trading_status: str


# ── US Equities ───────────────────────────────────────────────────────────────

US_EQUITIES: list[AssetRecord] = [
    {"internal_symbol": "US_EQ_AAPL",  "display_symbol": "AAPL",  "asset_type": "equity_us", "exchange": "NASDAQ", "currency": "USD", "country": "US", "yahoo_symbol": "AAPL"},
    {"internal_symbol": "US_EQ_MSFT",  "display_symbol": "MSFT",  "asset_type": "equity_us", "exchange": "NASDAQ", "currency": "USD", "country": "US", "yahoo_symbol": "MSFT"},
    {"internal_symbol": "US_EQ_NVDA",  "display_symbol": "NVDA",  "asset_type": "equity_us", "exchange": "NASDAQ", "currency": "USD", "country": "US", "yahoo_symbol": "NVDA"},
    {"internal_symbol": "US_EQ_AMZN",  "display_symbol": "AMZN",  "asset_type": "equity_us", "exchange": "NASDAQ", "currency": "USD", "country": "US", "yahoo_symbol": "AMZN"},
    {"internal_symbol": "US_EQ_GOOGL", "display_symbol": "GOOGL", "asset_type": "equity_us", "exchange": "NASDAQ", "currency": "USD", "country": "US", "yahoo_symbol": "GOOGL"},
    {"internal_symbol": "US_EQ_GOOG",  "display_symbol": "GOOG",  "asset_type": "equity_us", "exchange": "NASDAQ", "currency": "USD", "country": "US", "yahoo_symbol": "GOOG"},
    {"internal_symbol": "US_EQ_META",  "display_symbol": "META",  "asset_type": "equity_us", "exchange": "NASDAQ", "currency": "USD", "country": "US", "yahoo_symbol": "META"},
    {"internal_symbol": "US_EQ_TSLA",  "display_symbol": "TSLA",  "asset_type": "equity_us", "exchange": "NASDAQ", "currency": "USD", "country": "US", "yahoo_symbol": "TSLA"},
    {"internal_symbol": "US_EQ_BRK_B", "display_symbol": "BRK-B", "asset_type": "equity_us", "exchange": "NYSE",   "currency": "USD", "country": "US", "yahoo_symbol": "BRK-B"},
    {"internal_symbol": "US_EQ_LLY",   "display_symbol": "LLY",   "asset_type": "equity_us", "exchange": "NYSE",   "currency": "USD", "country": "US", "yahoo_symbol": "LLY"},
    {"internal_symbol": "US_EQ_AVGO",  "display_symbol": "AVGO",  "asset_type": "equity_us", "exchange": "NASDAQ", "currency": "USD", "country": "US", "yahoo_symbol": "AVGO"},
    {"internal_symbol": "US_EQ_V",     "display_symbol": "V",     "asset_type": "equity_us", "exchange": "NYSE",   "currency": "USD", "country": "US", "yahoo_symbol": "V"},
    {"internal_symbol": "US_EQ_JPM",   "display_symbol": "JPM",   "asset_type": "equity_us", "exchange": "NYSE",   "currency": "USD", "country": "US", "yahoo_symbol": "JPM"},
    {"internal_symbol": "US_EQ_UNH",   "display_symbol": "UNH",   "asset_type": "equity_us", "exchange": "NYSE",   "currency": "USD", "country": "US", "yahoo_symbol": "UNH"},
    {"internal_symbol": "US_EQ_MA",    "display_symbol": "MA",    "asset_type": "equity_us", "exchange": "NYSE",   "currency": "USD", "country": "US", "yahoo_symbol": "MA"},
    {"internal_symbol": "US_EQ_COST",  "display_symbol": "COST",  "asset_type": "equity_us", "exchange": "NASDAQ", "currency": "USD", "country": "US", "yahoo_symbol": "COST"},
    {"internal_symbol": "US_EQ_JNJ",   "display_symbol": "JNJ",   "asset_type": "equity_us", "exchange": "NYSE",   "currency": "USD", "country": "US", "yahoo_symbol": "JNJ"},
    {"internal_symbol": "US_EQ_HD",    "display_symbol": "HD",    "asset_type": "equity_us", "exchange": "NYSE",   "currency": "USD", "country": "US", "yahoo_symbol": "HD"},
    {"internal_symbol": "US_EQ_PG",    "display_symbol": "PG",    "asset_type": "equity_us", "exchange": "NYSE",   "currency": "USD", "country": "US", "yahoo_symbol": "PG"},
    {"internal_symbol": "US_EQ_MRK",   "display_symbol": "MRK",   "asset_type": "equity_us", "exchange": "NYSE",   "currency": "USD", "country": "US", "yahoo_symbol": "MRK"},
    {"internal_symbol": "US_ETF_SPY",  "display_symbol": "SPY",   "asset_type": "index",     "exchange": "NYSE",   "currency": "USD", "country": "US", "yahoo_symbol": "SPY"},
    {"internal_symbol": "US_ETF_QQQ",  "display_symbol": "QQQ",   "asset_type": "index",     "exchange": "NASDAQ", "currency": "USD", "country": "US", "yahoo_symbol": "QQQ"},
]

# ── Indian Equities ───────────────────────────────────────────────────────────

INDIA_EQUITIES: list[AssetRecord] = [
    {"internal_symbol": "INDIA_EQ_RELIANCE",   "display_symbol": "RELIANCE",   "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "RELIANCE.NS"},
    {"internal_symbol": "INDIA_EQ_TCS",        "display_symbol": "TCS",        "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "TCS.NS"},
    {"internal_symbol": "INDIA_EQ_HDFCBANK",   "display_symbol": "HDFCBANK",   "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "HDFCBANK.NS"},
    {"internal_symbol": "INDIA_EQ_ICICIBANK",  "display_symbol": "ICICIBANK",  "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "ICICIBANK.NS"},
    {"internal_symbol": "INDIA_EQ_INFY",       "display_symbol": "INFY",       "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "INFY.NS"},
    {"internal_symbol": "INDIA_EQ_HINDUNILVR", "display_symbol": "HINDUNILVR", "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "HINDUNILVR.NS"},
    {"internal_symbol": "INDIA_EQ_ITC",        "display_symbol": "ITC",        "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "ITC.NS"},
    {"internal_symbol": "INDIA_EQ_SBIN",       "display_symbol": "SBIN",       "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "SBIN.NS"},
    {"internal_symbol": "INDIA_EQ_BHARTIARTL", "display_symbol": "BHARTIARTL", "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "BHARTIARTL.NS"},
    {"internal_symbol": "INDIA_EQ_KOTAKBANK",  "display_symbol": "KOTAKBANK",  "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "KOTAKBANK.NS"},
    {"internal_symbol": "INDIA_EQ_LT",         "display_symbol": "LT",         "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "LT.NS"},
    {"internal_symbol": "INDIA_EQ_AXISBANK",   "display_symbol": "AXISBANK",   "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "AXISBANK.NS"},
    {"internal_symbol": "INDIA_EQ_ASIANPAINT", "display_symbol": "ASIANPAINT", "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "ASIANPAINT.NS"},
    {"internal_symbol": "INDIA_EQ_MARUTI",     "display_symbol": "MARUTI",     "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "MARUTI.NS"},
    {"internal_symbol": "INDIA_EQ_SUNPHARMA",  "display_symbol": "SUNPHARMA",  "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "SUNPHARMA.NS"},
    {"internal_symbol": "INDIA_EQ_TITAN",      "display_symbol": "TITAN",      "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "TITAN.NS"},
    {"internal_symbol": "INDIA_EQ_ULTRACEMCO", "display_symbol": "ULTRACEMCO", "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "ULTRACEMCO.NS"},
    {"internal_symbol": "INDIA_EQ_HCLTECH",    "display_symbol": "HCLTECH",    "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "HCLTECH.NS"},
    {"internal_symbol": "INDIA_EQ_BAJFINANCE", "display_symbol": "BAJFINANCE", "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "BAJFINANCE.NS"},
    {"internal_symbol": "INDIA_EQ_ADANIENT",   "display_symbol": "ADANIENT",   "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "ADANIENT.NS"},
    {"internal_symbol": "INDIA_EQ_NTPC",       "display_symbol": "NTPC",       "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "NTPC.NS"},
    {"internal_symbol": "INDIA_EQ_TATASTEEL",  "display_symbol": "TATASTEEL",  "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "TATASTEEL.NS"},
    {"internal_symbol": "INDIA_EQ_POWERGRID",  "display_symbol": "POWERGRID",  "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "POWERGRID.NS"},
    {"internal_symbol": "INDIA_EQ_MM",         "display_symbol": "M&M",        "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "M&M.NS"},
    {"internal_symbol": "INDIA_EQ_INDUSINDBK", "display_symbol": "INDUSINDBK", "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "INDUSINDBK.NS"},
    {"internal_symbol": "INDIA_EQ_JSWSTEEL",   "display_symbol": "JSWSTEEL",   "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "JSWSTEEL.NS"},
    {"internal_symbol": "INDIA_EQ_TATAMOTORS", "display_symbol": "TATAMOTORS", "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "TATAMOTORS.NS"},
    {"internal_symbol": "INDIA_EQ_GRASIM",     "display_symbol": "GRASIM",     "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "GRASIM.NS"},
    {"internal_symbol": "INDIA_EQ_ADANIPORTS", "display_symbol": "ADANIPORTS", "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "ADANIPORTS.NS"},
    {"internal_symbol": "INDIA_EQ_COALINDIA",  "display_symbol": "COALINDIA",  "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "COALINDIA.NS"},
    {"internal_symbol": "INDIA_EQ_SBILIFE",    "display_symbol": "SBILIFE",    "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "SBILIFE.NS"},
    {"internal_symbol": "INDIA_EQ_HDFCLIFE",   "display_symbol": "HDFCLIFE",   "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "HDFCLIFE.NS"},
    {"internal_symbol": "INDIA_EQ_TECHM",      "display_symbol": "TECHM",      "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "TECHM.NS"},
    {"internal_symbol": "INDIA_EQ_BRITANNIA",  "display_symbol": "BRITANNIA",  "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "BRITANNIA.NS"},
    {"internal_symbol": "INDIA_EQ_CIPLA",      "display_symbol": "CIPLA",      "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "CIPLA.NS"},
    {"internal_symbol": "INDIA_EQ_EICHERMOT",  "display_symbol": "EICHERMOT",  "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "EICHERMOT.NS"},
    {"internal_symbol": "INDIA_EQ_HINDALCO",   "display_symbol": "HINDALCO",   "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "HINDALCO.NS"},
    {"internal_symbol": "INDIA_EQ_APOLLOHOSP", "display_symbol": "APOLLOHOSP", "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "APOLLOHOSP.NS"},
    {"internal_symbol": "INDIA_EQ_DRREDDY",    "display_symbol": "DRREDDY",    "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "DRREDDY.NS"},
    {"internal_symbol": "INDIA_EQ_DIVISLAB",   "display_symbol": "DIVISLAB",   "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "DIVISLAB.NS"},
    {"internal_symbol": "INDIA_EQ_BPCL",       "display_symbol": "BPCL",       "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "BPCL.NS"},
    {"internal_symbol": "INDIA_EQ_BAJAJ_AUTO", "display_symbol": "BAJAJ-AUTO", "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "BAJAJ-AUTO.NS"},
    {"internal_symbol": "INDIA_EQ_ONGC",       "display_symbol": "ONGC",       "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "ONGC.NS"},
    {"internal_symbol": "INDIA_EQ_NESTLEIND",  "display_symbol": "NESTLEIND",  "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "NESTLEIND.NS"},
    {"internal_symbol": "INDIA_EQ_UPL",        "display_symbol": "UPL",        "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "UPL.NS"},
    {"internal_symbol": "INDIA_EQ_HEROMOTOCO", "display_symbol": "HEROMOTOCO", "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "HEROMOTOCO.NS"},
    {"internal_symbol": "INDIA_EQ_WIPRO",      "display_symbol": "WIPRO",      "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "WIPRO.NS"},
    {"internal_symbol": "INDIA_EQ_LTIM",       "display_symbol": "LTIM",       "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "LTIM.NS"},
    {"internal_symbol": "INDIA_EQ_BAJAJFINSV", "display_symbol": "BAJAJFINSV", "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "BAJAJFINSV.NS"},
    {"internal_symbol": "INDIA_EQ_TATACHEM",   "display_symbol": "TATACHEM",   "asset_type": "equity_india", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "TATACHEM.NS"},
]

# ── Indian Indices ────────────────────────────────────────────────────────────

INDIA_INDICES: list[AssetRecord] = [
    {"internal_symbol": "INDIA_IDX_NIFTY50",  "display_symbol": "NIFTY 50",    "asset_type": "index", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "^NSEI"},
    {"internal_symbol": "INDIA_IDX_NIFTYBNK", "display_symbol": "NIFTY BANK",  "asset_type": "index", "exchange": "NSE", "currency": "INR", "country": "IN", "yahoo_symbol": "^NSEBANK"},
    {"internal_symbol": "INDIA_IDX_SENSEX",   "display_symbol": "SENSEX",      "asset_type": "index", "exchange": "BSE", "currency": "INR", "country": "IN", "yahoo_symbol": "^BSESN"},
]

# ── Global Indices ────────────────────────────────────────────────────────────

GLOBAL_INDICES: list[AssetRecord] = [
    {"internal_symbol": "GLB_IDX_GSPC",  "display_symbol": "S&P 500",     "asset_type": "index", "exchange": "NYSE",  "currency": "USD", "country": "US", "yahoo_symbol": "^GSPC"},
    {"internal_symbol": "GLB_IDX_N225",  "display_symbol": "Nikkei 225",  "asset_type": "index", "exchange": "TSE",   "currency": "JPY", "country": "JP", "yahoo_symbol": "^N225"},
    {"internal_symbol": "GLB_IDX_FTSE",  "display_symbol": "FTSE 100",    "asset_type": "index", "exchange": "LSE",   "currency": "GBP", "country": "GB", "yahoo_symbol": "^FTSE"},
    {"internal_symbol": "GLB_IDX_GDAXI", "display_symbol": "DAX",         "asset_type": "index", "exchange": "XETRA", "currency": "EUR", "country": "DE", "yahoo_symbol": "^GDAXI"},
    {"internal_symbol": "GLB_IDX_HSI",   "display_symbol": "Hang Seng",   "asset_type": "index", "exchange": "HKEX",  "currency": "HKD", "country": "HK", "yahoo_symbol": "^HSI"},
]

# ── Crypto ────────────────────────────────────────────────────────────────────

CRYPTO_ASSETS: list[AssetRecord] = [
    {"internal_symbol": "CRYPTO_BTC_USDT",   "display_symbol": "BTC/USDT",   "asset_type": "crypto", "exchange": "BINANCE", "currency": "USDT", "ccxt_symbol": "BTC/USDT",   "coingecko_id": "bitcoin"},
    {"internal_symbol": "CRYPTO_ETH_USDT",   "display_symbol": "ETH/USDT",   "asset_type": "crypto", "exchange": "BINANCE", "currency": "USDT", "ccxt_symbol": "ETH/USDT",   "coingecko_id": "ethereum"},
    {"internal_symbol": "CRYPTO_SOL_USDT",   "display_symbol": "SOL/USDT",   "asset_type": "crypto", "exchange": "BINANCE", "currency": "USDT", "ccxt_symbol": "SOL/USDT",   "coingecko_id": "solana"},
    {"internal_symbol": "CRYPTO_BNB_USDT",   "display_symbol": "BNB/USDT",   "asset_type": "crypto", "exchange": "BINANCE", "currency": "USDT", "ccxt_symbol": "BNB/USDT",   "coingecko_id": "binancecoin"},
    {"internal_symbol": "CRYPTO_XRP_USDT",   "display_symbol": "XRP/USDT",   "asset_type": "crypto", "exchange": "BINANCE", "currency": "USDT", "ccxt_symbol": "XRP/USDT",   "coingecko_id": "ripple"},
    {"internal_symbol": "CRYPTO_ADA_USDT",   "display_symbol": "ADA/USDT",   "asset_type": "crypto", "exchange": "BINANCE", "currency": "USDT", "ccxt_symbol": "ADA/USDT",   "coingecko_id": "cardano"},
    {"internal_symbol": "CRYPTO_DOGE_USDT",  "display_symbol": "DOGE/USDT",  "asset_type": "crypto", "exchange": "BINANCE", "currency": "USDT", "ccxt_symbol": "DOGE/USDT",  "coingecko_id": "dogecoin"},
    {"internal_symbol": "CRYPTO_MATIC_USDT", "display_symbol": "MATIC/USDT", "asset_type": "crypto", "exchange": "BINANCE", "currency": "USDT", "ccxt_symbol": "MATIC/USDT", "coingecko_id": "matic-network"},
]

# ── Combined registry ─────────────────────────────────────────────────────────

ALL_ASSETS: list[AssetRecord] = US_EQUITIES + INDIA_EQUITIES + INDIA_INDICES + GLOBAL_INDICES + CRYPTO_ASSETS

# Lookup maps
_BY_INTERNAL: dict[str, AssetRecord] = {a["internal_symbol"]: a for a in ALL_ASSETS}
_BY_YAHOO: dict[str, AssetRecord] = {a["yahoo_symbol"]: a for a in ALL_ASSETS if "yahoo_symbol" in a}
_BY_CCXT: dict[str, AssetRecord] = {a["ccxt_symbol"]: a for a in ALL_ASSETS if "ccxt_symbol" in a}
_BY_DISPLAY: dict[str, AssetRecord] = {a["display_symbol"].upper(): a for a in ALL_ASSETS}


def get_by_internal(internal_symbol: str) -> AssetRecord | None:
    return _BY_INTERNAL.get(internal_symbol)


def get_by_yahoo(yahoo_symbol: str) -> AssetRecord | None:
    return _BY_YAHOO.get(yahoo_symbol)


def get_by_ccxt(ccxt_symbol: str) -> AssetRecord | None:
    return _BY_CCXT.get(ccxt_symbol)


def get_by_display(display_symbol: str) -> AssetRecord | None:
    return _BY_DISPLAY.get(display_symbol.upper())


def list_by_type(asset_type: str) -> list[AssetRecord]:
    return [a for a in ALL_ASSETS if a["asset_type"] == asset_type]
