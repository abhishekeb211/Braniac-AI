"""
Unified OHLCV source router.

The public contract remains fetch_ohlcv(asset, start, end, interval) ->
(DataFrame, source). Internally the router now keeps an ordered attempt
trail so API/CLI callers can expose which providers were tried before a
fallback succeeded.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Callable

import pandas as pd

from config.settings import get_settings
from market_ai.data.assets.symbol_registry import AssetRecord
from market_ai.data.sources.alpha_vantage_client import AlphaVantageClient
from market_ai.data.sources.angel_smartapi_client import AngelSmartAPIClient
from market_ai.data.sources.ccxt_client import CcxtClient
from market_ai.data.sources.coingecko_client import CoinGeckoClient
from market_ai.data.sources.eodhd_client import EodhdClient
from market_ai.data.sources.finnhub_client import FinnhubClient
from market_ai.data.sources.polygon_client import PolygonClient
from market_ai.data.sources.provider_catalog import tool_capabilities
from market_ai.data.sources.stooq_client import StooqClient
from market_ai.data.sources.tiingo_client import TiingoClient
from market_ai.data.sources.twelvedata_client import TwelveDataClient
from market_ai.data.sources.yahoo_client import YahooClient
from market_ai.data.sources.zerodha_client import ZerodhaClient

logger = logging.getLogger(__name__)
settings = get_settings()

_yahoo = YahooClient()
_stooq = StooqClient()
_alpha_vantage = AlphaVantageClient()
_coingecko = CoinGeckoClient()
_eodhd = EodhdClient()
_finnhub = FinnhubClient()
_polygon = PolygonClient()
_angel = AngelSmartAPIClient()
_zerodha = ZerodhaClient()
_tiingo = TiingoClient()
_twelvedata = TwelveDataClient()

_EOD_INTERVALS = ["1d", "1w", "1M"]
_EQUITY_INTRADAY_INTERVALS = ["1h", "15m", "5m", "3m", "1m"]
_CRYPTO_INTRADAY_INTERVALS = ["4h", "1h", "15m", "5m", "3m", "1m"]
_CCXT_INTERVAL_MAP = {
    "1d": "1d",
    "1w": "1w",
    "1M": "1M",
    "4h": "4h",
    "1h": "1h",
    "15m": "15m",
    "5m": "5m",
    "3m": "3m",
    "1m": "1m",
}
_ANGEL_INTERVAL_MAP = {
    "1d": "ONE_DAY",
    "1h": "ONE_HOUR",
    "15m": "FIFTEEN_MINUTE",
    "5m": "FIVE_MINUTE",
    "3m": "THREE_MINUTE",
    "1m": "ONE_MINUTE",
}
_ZERODHA_INTERVAL_MAP = {
    "1d": "day",
    "1h": "60minute",
    "15m": "15minute",
    "5m": "5minute",
    "3m": "3minute",
    "1m": "minute",
}
_INTRADAY_LOOKBACK_DAYS = {
    "1m": 7,
    "3m": 30,
    "5m": 60,
    "15m": 60,
    "1h": 730,
    "4h": 730,
}

_SOURCE_TO_TOOL_MAP = {
    "yfinance": "yfinance",
    "alpha_vantage": "alpha-vantage",
    "ccxt": "ccxt",
    "finnhub": "finnhub-python",
    "twelvedata": "twelvedata",
    "polygon": "polygon-api-client",
    "tiingo": "tiingo",
    "eodhd": "eodhd",
}


def _enabled_tools() -> set[str] | None:
    """Return enabled tool names from capability matrix, or None on lookup failure."""
    try:
        return {
            str(capability["name"])
            for capability in tool_capabilities()
            if bool(capability.get("enabled"))
        }
    except Exception as exc:
        logger.warning("Provider capability lookup failed; running fail-open source routing: %s", exc)
        return None


def _is_source_enabled(source_name: str, enabled: set[str] | None = None) -> bool:
    """Return whether a source is enabled; unknown sources stay enabled by default."""
    mapped_source = source_name.split(":", 1)[0]
    tool_name = _SOURCE_TO_TOOL_MAP.get(mapped_source)
    if tool_name is None:
        return True
    if enabled is None:
        enabled = _enabled_tools()
    if enabled is None:
        return True
    return tool_name in enabled


def _append_disabled_attempt(
    attempts: list["FetchAttempt"], source: str, provider_symbol: str
) -> None:
    attempts.append(
        FetchAttempt(
            source=source,
            provider_symbol=provider_symbol,
            status="skipped",
            error="provider capability disabled",
        )
    )


@dataclass
class FetchAttempt:
    source: str
    provider_symbol: str
    status: str
    rows: int = 0
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "provider_symbol": self.provider_symbol,
            "status": self.status,
            "rows": self.rows,
            "error": self.error,
        }


@dataclass
class FetchResult:
    dataframe: pd.DataFrame
    source: str
    attempts: list[FetchAttempt] = field(default_factory=list)

    @property
    def source_attempts(self) -> list[dict[str, object]]:
        return [attempt.to_dict() for attempt in self.attempts]


def fetch_ohlcv(
    asset: AssetRecord,
    start: date,
    end: date,
    interval: str = "1d",
) -> tuple[pd.DataFrame, str]:
    """Backward-compatible fetch contract used by existing workers/tests."""
    result = fetch_ohlcv_with_metadata(asset, start, end, interval)
    return result.dataframe, result.source


def fetch_ohlcv_with_metadata(
    asset: AssetRecord,
    start: date,
    end: date,
    interval: str = "1d",
) -> FetchResult:
    """Fetch OHLCV bars and retain an auditable source-attempt trail."""
    if settings.app_env == "testing":
        return FetchResult(
            dataframe=_fixture_ohlcv(asset, start, end),
            source="fixture",
            attempts=[
                FetchAttempt(
                    source="fixture",
                    provider_symbol=asset.get("internal_symbol", "FIXTURE"),
                    status="success",
                )
            ],
        )

    asset_type = asset.get("asset_type", "")
    country = (asset.get("country") or "").upper()

    if asset_type in ("equity_us", "index_us") or (asset_type == "index" and country == "US"):
        return _fetch_us_equity(asset, start, end, interval)

    if asset_type in ("equity_india", "index_india") or (asset_type == "index" and country == "IN"):
        return _fetch_india_equity(asset, start, end, interval)

    if asset_type == "crypto":
        return _fetch_crypto(asset, start, end, interval)

    if asset_type == "index":
        return _fetch_global_index(asset, start, end, interval)

    return _fetch_generic(asset, start, end, interval)


def supported_intervals(asset: AssetRecord, include_intraday: bool = False) -> list[str]:
    """Return canonical intervals that this app can request for the asset."""
    asset_type = asset.get("asset_type", "")
    intervals = list(_EOD_INTERVALS)
    if include_intraday:
        intervals.extend(_CRYPTO_INTRADAY_INTERVALS if asset_type == "crypto" else _EQUITY_INTRADAY_INTERVALS)
    return intervals


def default_history_start(asset: AssetRecord, interval: str, end: date | None = None) -> date:
    """
    Choose a practical provider start date.

    Daily/weekly/monthly requests are intentionally early so providers return
    whatever full history they have. Intraday sources generally cap history,
    so the start is constrained to a realistic provider lookback.
    """
    end = end or date.today()
    if interval in _INTRADAY_LOOKBACK_DAYS:
        return end - timedelta(days=_INTRADAY_LOOKBACK_DAYS[interval])

    asset_type = asset.get("asset_type", "")
    country = (asset.get("country") or "").upper()
    if asset_type == "crypto":
        return date(2009, 1, 1)
    if country == "IN":
        return date(1990, 1, 1)
    return date(1900, 1, 1)


def _fetch_us_equity(
    asset: AssetRecord, start: date, end: date, interval: str
) -> FetchResult:
    attempts: list[FetchAttempt] = []
    enabled = _enabled_tools()
    yahoo_sym = asset.get("yahoo_symbol") or asset.get("display_symbol", "")
    stooq_sym = _to_stooq_symbol(asset)
    alpha_sym = _to_alpha_symbol(asset)

    if _is_source_enabled(YahooClient.SOURCE_NAME, enabled):
        result = _try_source(attempts, YahooClient.SOURCE_NAME, yahoo_sym, lambda: _yahoo.fetch_ohlcv(yahoo_sym, start, end, interval))
        if result is not None:
            return result
    else:
        _append_disabled_attempt(attempts, YahooClient.SOURCE_NAME, yahoo_sym)

    if stooq_sym:
        result = _try_source(attempts, StooqClient.SOURCE_NAME, stooq_sym, lambda: _stooq.fetch_ohlcv(stooq_sym, start, end, interval))
        if result is not None:
            return result

    if alpha_sym:
        if _is_source_enabled(AlphaVantageClient.SOURCE_NAME, enabled):
            result = _try_source(
                attempts,
                AlphaVantageClient.SOURCE_NAME,
                alpha_sym,
                lambda: _alpha_vantage.fetch_ohlcv(alpha_sym, start, end, interval),
            )
            if result is not None:
                return result
        else:
            _append_disabled_attempt(attempts, AlphaVantageClient.SOURCE_NAME, alpha_sym)

    finnhub_sym = _to_finnhub_symbol(asset)
    if finnhub_sym:
        if _is_source_enabled(FinnhubClient.SOURCE_NAME, enabled):
            result = _try_source(
                attempts,
                FinnhubClient.SOURCE_NAME,
                finnhub_sym,
                lambda: _finnhub.fetch_ohlcv(finnhub_sym, start, end, interval),
            )
            if result is not None:
                return result
        else:
            _append_disabled_attempt(attempts, FinnhubClient.SOURCE_NAME, finnhub_sym)

    twelvedata_sym = _to_twelvedata_symbol(asset)
    if twelvedata_sym:
        if _is_source_enabled(TwelveDataClient.SOURCE_NAME, enabled):
            result = _try_source(
                attempts,
                TwelveDataClient.SOURCE_NAME,
                twelvedata_sym,
                lambda: _twelvedata.fetch_ohlcv(twelvedata_sym, start, end, interval),
            )
            if result is not None:
                return result
        else:
            _append_disabled_attempt(attempts, TwelveDataClient.SOURCE_NAME, twelvedata_sym)

    polygon_sym = _to_polygon_symbol(asset)
    if polygon_sym:
        if _is_source_enabled(PolygonClient.SOURCE_NAME, enabled):
            result = _try_source(
                attempts,
                PolygonClient.SOURCE_NAME,
                polygon_sym,
                lambda: _polygon.fetch_ohlcv(polygon_sym, start, end, interval),
            )
            if result is not None:
                return result
        else:
            _append_disabled_attempt(attempts, PolygonClient.SOURCE_NAME, polygon_sym)

    tiingo_sym = _to_tiingo_symbol(asset)
    if tiingo_sym:
        if _is_source_enabled(TiingoClient.SOURCE_NAME, enabled):
            result = _try_source(
                attempts,
                TiingoClient.SOURCE_NAME,
                tiingo_sym,
                lambda: _tiingo.fetch_ohlcv(tiingo_sym, start, end, interval),
            )
            if result is not None:
                return result
        else:
            _append_disabled_attempt(attempts, TiingoClient.SOURCE_NAME, tiingo_sym)

    eodhd_sym = _to_eodhd_symbol(asset)
    if eodhd_sym:
        if _is_source_enabled(EodhdClient.SOURCE_NAME, enabled):
            result = _try_source(
                attempts,
                EodhdClient.SOURCE_NAME,
                eodhd_sym,
                lambda: _eodhd.fetch_ohlcv(eodhd_sym, start, end, interval),
            )
            if result is not None:
                return result
        else:
            _append_disabled_attempt(attempts, EodhdClient.SOURCE_NAME, eodhd_sym)

    logger.error("All US equity sources exhausted for %s", asset.get("internal_symbol"))
    return FetchResult(pd.DataFrame(), "none", attempts)


def _fetch_global_index(
    asset: AssetRecord, start: date, end: date, interval: str
) -> FetchResult:
    attempts: list[FetchAttempt] = []
    enabled = _enabled_tools()
    yahoo_sym = asset.get("yahoo_symbol", "")
    if _is_source_enabled(YahooClient.SOURCE_NAME, enabled):
        result = _try_source(attempts, YahooClient.SOURCE_NAME, yahoo_sym, lambda: _yahoo.fetch_ohlcv(yahoo_sym, start, end, interval))
        if result is not None:
            return result
    else:
        _append_disabled_attempt(attempts, YahooClient.SOURCE_NAME, yahoo_sym)
    return FetchResult(pd.DataFrame(), "none", attempts)


def _fetch_india_equity(
    asset: AssetRecord, start: date, end: date, interval: str
) -> FetchResult:
    attempts: list[FetchAttempt] = []
    enabled = _enabled_tools()
    yahoo_symbols = _india_yahoo_symbols(asset)
    if _is_source_enabled(YahooClient.SOURCE_NAME, enabled):
        for yahoo_sym in yahoo_symbols:
            result = _try_source(attempts, YahooClient.SOURCE_NAME, yahoo_sym, lambda s=yahoo_sym: _yahoo.fetch_ohlcv(s, start, end, interval))
            if result is not None:
                return result
    else:
        _append_disabled_attempt(attempts, YahooClient.SOURCE_NAME, yahoo_symbols[0] if yahoo_symbols else "")

    angel_interval = _ANGEL_INTERVAL_MAP.get(interval)
    if _angel.is_available() and angel_interval:
        token = asset.get("angel_token")
        exchange = asset.get("exchange") or "NSE"
        if token:
            result = _try_source(
                attempts,
                AngelSmartAPIClient.SOURCE_NAME,
                str(token),
                lambda: _angel.fetch_ohlcv(str(token), exchange, start, end, angel_interval),
            )
            if result is not None:
                return result
        else:
            attempts.append(FetchAttempt(AngelSmartAPIClient.SOURCE_NAME, "", "skipped", error="missing angel_token"))

    zerodha_interval = _ZERODHA_INTERVAL_MAP.get(interval)
    if _zerodha.is_available() and zerodha_interval:
        token = asset.get("zerodha_token")
        if token:
            result = _try_source(
                attempts,
                ZerodhaClient.SOURCE_NAME,
                str(token),
                lambda: _zerodha.fetch_ohlcv(int(token), start, end, zerodha_interval),
            )
            if result is not None:
                return result
        else:
            attempts.append(FetchAttempt(ZerodhaClient.SOURCE_NAME, "", "skipped", error="missing zerodha_token"))

    logger.error("All India equity sources exhausted for %s", asset.get("internal_symbol"))
    return FetchResult(pd.DataFrame(), "none", attempts)


def _fetch_crypto(
    asset: AssetRecord, start: date, end: date, interval: str
) -> FetchResult:
    attempts: list[FetchAttempt] = []
    enabled = _enabled_tools()
    timeframe = _CCXT_INTERVAL_MAP.get(interval, "1d")
    since_dt = datetime(start.year, start.month, start.day, tzinfo=timezone.utc)
    end_dt = datetime(end.year, end.month, end.day, 23, 59, 59, tzinfo=timezone.utc)
    ccxt_sym = asset.get("ccxt_symbol", "")
    finnhub_sym = _to_finnhub_crypto_symbol(ccxt_sym)
    twelvedata_sym = _to_twelvedata_crypto_symbol(asset)

    if ccxt_sym:
        if _is_source_enabled(CcxtClient.SOURCE_NAME, enabled):
            exchange_ids = _crypto_exchange_chain()
            for exchange_id in exchange_ids:
                client = CcxtClient(exchange_id)
                for symbol in _crypto_symbols_for_exchange(ccxt_sym, exchange_id):
                    source_name = f"{CcxtClient.SOURCE_NAME}:{exchange_id}"
                    result = _try_source(
                        attempts,
                        source_name,
                        symbol,
                        lambda c=client, s=symbol: c.fetch_ohlcv(s, timeframe=timeframe, since=since_dt, end=end_dt),
                    )
                    if result is not None:
                        return result
        else:
            _append_disabled_attempt(attempts, CcxtClient.SOURCE_NAME, ccxt_sym)

    if finnhub_sym:
        if _is_source_enabled(FinnhubClient.SOURCE_NAME, enabled):
            result = _try_source(
                attempts,
                FinnhubClient.SOURCE_NAME,
                finnhub_sym,
                lambda: _finnhub.fetch_ohlcv(finnhub_sym, start, end, interval),
            )
            if result is not None:
                return result
        else:
            _append_disabled_attempt(attempts, FinnhubClient.SOURCE_NAME, finnhub_sym)

    if twelvedata_sym:
        if _is_source_enabled(TwelveDataClient.SOURCE_NAME, enabled):
            result = _try_source(
                attempts,
                TwelveDataClient.SOURCE_NAME,
                twelvedata_sym,
                lambda: _twelvedata.fetch_ohlcv(twelvedata_sym, start, end, interval),
            )
            if result is not None:
                return result
        else:
            _append_disabled_attempt(attempts, TwelveDataClient.SOURCE_NAME, twelvedata_sym)

    yahoo_symbols = _crypto_yahoo_symbols(asset)
    if _is_source_enabled(YahooClient.SOURCE_NAME, enabled):
        for yahoo_sym in yahoo_symbols:
            result = _try_source(attempts, YahooClient.SOURCE_NAME, yahoo_sym, lambda s=yahoo_sym: _yahoo.fetch_ohlcv(s, start, end, interval))
            if result is not None:
                return result
    else:
        _append_disabled_attempt(attempts, YahooClient.SOURCE_NAME, yahoo_symbols[0] if yahoo_symbols else "")

    logger.error("All crypto sources exhausted for %s", asset.get("internal_symbol"))
    return FetchResult(pd.DataFrame(), "none", attempts)


def _fetch_generic(
    asset: AssetRecord, start: date, end: date, interval: str
) -> FetchResult:
    attempts: list[FetchAttempt] = []
    enabled = _enabled_tools()
    yahoo_sym = asset.get("yahoo_symbol") or asset.get("display_symbol", "")
    if _is_source_enabled(YahooClient.SOURCE_NAME, enabled):
        result = _try_source(attempts, YahooClient.SOURCE_NAME, yahoo_sym, lambda: _yahoo.fetch_ohlcv(yahoo_sym, start, end, interval))
        if result is not None:
            return result
    else:
        _append_disabled_attempt(attempts, YahooClient.SOURCE_NAME, yahoo_sym)
    logger.warning("Unknown asset_type %r for %s; no source returned data", asset.get("asset_type"), asset.get("internal_symbol"))
    return FetchResult(pd.DataFrame(), "none", attempts)


def _try_source(
    attempts: list[FetchAttempt],
    source: str,
    provider_symbol: str,
    fetcher: Callable[[], pd.DataFrame],
) -> FetchResult | None:
    if not provider_symbol:
        attempts.append(FetchAttempt(source=source, provider_symbol="", status="skipped", error="missing provider symbol"))
        return None

    try:
        df = _normalize_ohlcv(fetcher())
    except Exception as exc:
        logger.warning("%s failed for %s: %s", source, provider_symbol, exc)
        attempts.append(
            FetchAttempt(
                source=source,
                provider_symbol=provider_symbol,
                status="error",
                error=str(exc),
            )
        )
        return None

    rows = len(df)
    status = "success" if rows else "empty"
    attempts.append(FetchAttempt(source=source, provider_symbol=provider_symbol, status=status, rows=rows))
    if rows:
        return FetchResult(df, source, attempts)
    return None


def _normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()

    out = df.copy()
    out.columns = [str(col).lower() for col in out.columns]
    required = ["open", "high", "low", "close", "volume"]
    missing = [col for col in required if col not in out.columns]
    if missing:
        logger.warning("OHLCV payload missing columns: %s", ", ".join(missing))
        return pd.DataFrame()

    out = out[required].copy()
    out.index = pd.to_datetime(out.index, utc=True)
    out.index.name = "time"
    out = out.apply(pd.to_numeric, errors="coerce")
    out = out.dropna(subset=["close"])
    out = out[~out.index.duplicated(keep="last")].sort_index()
    return out


def _to_stooq_symbol(asset: AssetRecord) -> str:
    yahoo_sym = asset.get("yahoo_symbol") or asset.get("display_symbol", "")
    if not yahoo_sym or yahoo_sym.startswith("^") or "." in yahoo_sym:
        return ""
    return f"{yahoo_sym.upper()}.US"


def _to_alpha_symbol(asset: AssetRecord) -> str:
    yahoo_sym = asset.get("yahoo_symbol") or asset.get("display_symbol", "")
    if not yahoo_sym or yahoo_sym.startswith("^") or "." in yahoo_sym:
        return ""
    return yahoo_sym.upper()


def _to_finnhub_symbol(asset: AssetRecord) -> str:
    yahoo_sym = asset.get("yahoo_symbol") or asset.get("display_symbol", "")
    if not yahoo_sym or yahoo_sym.startswith("^") or "." in yahoo_sym:
        return ""
    return yahoo_sym.upper()


def _to_twelvedata_symbol(asset: AssetRecord) -> str:
    yahoo_sym = asset.get("yahoo_symbol") or asset.get("display_symbol", "")
    if not yahoo_sym or yahoo_sym.startswith("^") or "." in yahoo_sym:
        return ""
    return yahoo_sym.upper()


def _to_polygon_symbol(asset: AssetRecord) -> str:
    yahoo_sym = asset.get("yahoo_symbol") or asset.get("display_symbol", "")
    if not yahoo_sym or yahoo_sym.startswith("^") or "." in yahoo_sym:
        return ""
    return yahoo_sym.upper()


def _to_tiingo_symbol(asset: AssetRecord) -> str:
    yahoo_sym = asset.get("yahoo_symbol") or asset.get("display_symbol", "")
    if not yahoo_sym or yahoo_sym.startswith("^") or "." in yahoo_sym:
        return ""
    return yahoo_sym.upper()


def _to_eodhd_symbol(asset: AssetRecord) -> str:
    yahoo_sym = asset.get("yahoo_symbol") or asset.get("display_symbol", "")
    if not yahoo_sym or yahoo_sym.startswith("^") or "." in yahoo_sym:
        return ""
    return f"{yahoo_sym.upper()}.US"


def _india_yahoo_symbols(asset: AssetRecord) -> list[str]:
    symbols: list[str] = []
    primary = asset.get("yahoo_symbol", "")
    if primary:
        symbols.append(primary)

    display = asset.get("display_symbol", "")
    if display and "." not in display:
        for suffix in (".NS", ".BO"):
            candidate = f"{display}{suffix}"
            if candidate not in symbols:
                symbols.append(candidate)
    return symbols


def _crypto_exchange_chain() -> list[str]:
    preferred = settings.default_crypto_exchange.lower()
    chain = [preferred, "binance", "kraken", "coinbase"]
    return list(dict.fromkeys(exchange for exchange in chain if exchange))


def _crypto_symbols_for_exchange(ccxt_symbol: str, exchange_id: str) -> list[str]:
    symbols = [ccxt_symbol]
    if "/" in ccxt_symbol:
        base, quote = ccxt_symbol.split("/", 1)
        if quote.upper() in {"USDT", "BUSD", "USDC"} and exchange_id in {"kraken", "coinbase"}:
            symbols.append(f"{base}/USD")
    return list(dict.fromkeys(symbols))


def _crypto_yahoo_symbols(asset: AssetRecord) -> list[str]:
    symbols: list[str] = []
    if asset.get("yahoo_symbol"):
        symbols.append(asset["yahoo_symbol"])

    ccxt_sym = asset.get("ccxt_symbol", "")
    if "/" in ccxt_sym:
        base, quote = ccxt_sym.split("/", 1)
        yahoo_quote = "USD" if quote.upper() in {"USDT", "BUSD", "USDC"} else quote.upper()
        symbols.append(f"{base.upper()}-{yahoo_quote}")
    return list(dict.fromkeys(symbols))


def _to_finnhub_crypto_symbol(ccxt_symbol: str) -> str:
    if "/" not in ccxt_symbol:
        return ""
    base, quote = ccxt_symbol.split("/", 1)
    quote = quote.upper()
    normalized_quote = "USD" if quote in {"USDT", "BUSD", "USDC"} else quote
    return f"BINANCE:{base.upper()}{normalized_quote}"


def _to_twelvedata_crypto_symbol(asset: AssetRecord) -> str:
    ccxt_symbol = asset.get("ccxt_symbol", "")
    if "/" not in ccxt_symbol:
        return ""
    base, quote = ccxt_symbol.split("/", 1)
    quote = quote.upper()
    normalized_quote = "USD" if quote in {"USDT", "BUSD", "USDC"} else quote
    return f"{base.upper()}/{normalized_quote}"


def _fixture_ohlcv(asset: AssetRecord, start: date, end: date) -> pd.DataFrame:
    """Deterministic OHLCV fixture used by integration tests."""
    idx = pd.bdate_range(start=start, end=end, tz="UTC")
    if len(idx) < 60:
        idx = pd.bdate_range(end=pd.Timestamp(end, tz="UTC"), periods=80)

    seed = sum(ord(ch) for ch in asset.get("internal_symbol", "FIXTURE")) % 50
    base = 100.0 + seed
    rows = []
    for i, _ in enumerate(idx):
        close = base + i * 0.35 + ((i % 7) - 3) * 0.08
        rows.append(
            {
                "open": close - 0.2,
                "high": close + 1.0,
                "low": close - 1.0,
                "close": close,
                "volume": 100000.0 + i * 250.0,
            }
        )
    return pd.DataFrame(rows, index=idx)
