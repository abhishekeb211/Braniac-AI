from datetime import date
from unittest.mock import MagicMock

import pandas as pd

from market_ai.data.sources import source_router


def test_source_router_testing_fixture(monkeypatch):
    monkeypatch.setattr(source_router.settings, "app_env", "testing")
    df, source = source_router.fetch_ohlcv(
        {"internal_symbol": "US_EQ_AAPL", "asset_type": "equity_us"},
        date(2026, 1, 1),
        date(2026, 3, 31),
    )
    assert source == "fixture"
    assert not df.empty
    assert {"open", "high", "low", "close", "volume"}.issubset(df.columns)
    monkeypatch.setattr(source_router.settings, "app_env", "local")


def test_source_router_india_falls_back_to_angel(monkeypatch):
    monkeypatch.setattr(source_router.settings, "app_env", "local")
    empty = pd.DataFrame()
    fallback = pd.DataFrame(
        [{"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 100.0}],
        index=pd.date_range("2026-01-01", periods=1, tz="UTC"),
    )
    monkeypatch.setattr(source_router._yahoo, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._angel, "is_available", MagicMock(return_value=True))
    monkeypatch.setattr(source_router._angel, "fetch_ohlcv", MagicMock(return_value=fallback))

    df, source = source_router.fetch_ohlcv(
        {
            "internal_symbol": "INDIA_EQ_TEST",
            "display_symbol": "TEST",
            "asset_type": "equity_india",
            "yahoo_symbol": "TEST.NS",
            "angel_token": "123",
        },
        date(2026, 1, 1),
        date(2026, 1, 2),
    )
    assert source == "angel_smartapi"
    assert len(df) == 1


def test_source_router_us_falls_back_to_stooq(monkeypatch):
    monkeypatch.setattr(source_router.settings, "app_env", "local")
    empty = pd.DataFrame()
    fallback = pd.DataFrame(
        [{"open": 10.0, "high": 12.0, "low": 9.0, "close": 11.0, "volume": 500.0}],
        index=pd.date_range("2026-01-01", periods=1, tz="UTC"),
    )
    monkeypatch.setattr(source_router._yahoo, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._stooq, "fetch_ohlcv", MagicMock(return_value=fallback))
    monkeypatch.setattr(source_router._alpha_vantage, "fetch_ohlcv", MagicMock(return_value=empty))

    result = source_router.fetch_ohlcv_with_metadata(
        {
            "internal_symbol": "US_EQ_TEST",
            "display_symbol": "TEST",
            "asset_type": "equity_us",
            "country": "US",
            "yahoo_symbol": "TEST",
        },
        date(2026, 1, 1),
        date(2026, 1, 2),
    )

    assert result.source == "stooq"
    assert len(result.dataframe) == 1
    assert [attempt["status"] for attempt in result.source_attempts] == ["empty", "success"]


def test_supported_intervals_include_intraday_by_asset_type():
    equity_intervals = source_router.supported_intervals({"asset_type": "equity_us"}, include_intraday=True)
    crypto_intervals = source_router.supported_intervals({"asset_type": "crypto"}, include_intraday=True)

    assert {"1d", "1w", "1M", "1h", "5m", "3m"}.issubset(set(equity_intervals))
    assert {"1d", "1w", "1M", "4h", "3m", "1m"}.issubset(set(crypto_intervals))


def test_source_router_us_skips_disabled_yfinance_and_falls_back_to_stooq(monkeypatch):
    monkeypatch.setattr(source_router.settings, "app_env", "local")
    fallback = pd.DataFrame(
        [{"open": 10.0, "high": 12.0, "low": 9.0, "close": 11.0, "volume": 500.0}],
        index=pd.date_range("2026-01-01", periods=1, tz="UTC"),
    )

    yahoo_fetch = MagicMock(return_value=pd.DataFrame())
    monkeypatch.setattr(source_router._yahoo, "fetch_ohlcv", yahoo_fetch)
    monkeypatch.setattr(source_router._stooq, "fetch_ohlcv", MagicMock(return_value=fallback))
    monkeypatch.setattr(
        source_router,
        "tool_capabilities",
        lambda: [
            {"name": "yfinance", "enabled": False},
            {"name": "alpha-vantage", "enabled": True},
        ],
    )

    result = source_router.fetch_ohlcv_with_metadata(
        {
            "internal_symbol": "US_EQ_TEST",
            "display_symbol": "TEST",
            "asset_type": "equity_us",
            "country": "US",
            "yahoo_symbol": "TEST",
        },
        date(2026, 1, 1),
        date(2026, 1, 2),
    )

    yahoo_fetch.assert_not_called()
    assert result.source == "stooq"
    assert result.source_attempts[0]["status"] == "skipped"
    assert any(attempt["status"] == "success" for attempt in result.source_attempts)


def test_source_router_crypto_skips_disabled_ccxt_and_falls_back_to_yahoo(monkeypatch):
    monkeypatch.setattr(source_router.settings, "app_env", "local")
    fallback = pd.DataFrame(
        [{"open": 1.0, "high": 1.5, "low": 0.9, "close": 1.2, "volume": 1000.0}],
        index=pd.date_range("2026-01-01", periods=1, tz="UTC"),
    )

    yahoo_fetch = MagicMock(return_value=fallback)
    monkeypatch.setattr(source_router._yahoo, "fetch_ohlcv", yahoo_fetch)
    monkeypatch.setattr(
        source_router,
        "tool_capabilities",
        lambda: [
            {"name": "ccxt", "enabled": False},
            {"name": "yfinance", "enabled": True},
        ],
    )

    result = source_router.fetch_ohlcv_with_metadata(
        {
            "internal_symbol": "CRYPTO_BTC",
            "asset_type": "crypto",
            "ccxt_symbol": "BTC/USDT",
            "yahoo_symbol": "BTC-USD",
        },
        date(2026, 1, 1),
        date(2026, 1, 2),
    )

    assert result.source == "yfinance"
    assert result.source_attempts[0]["status"] == "skipped"
    assert result.source_attempts[-1]["status"] == "success"


def test_source_router_us_falls_back_to_finnhub_after_primary_sources_empty(monkeypatch):
    monkeypatch.setattr(source_router.settings, "app_env", "local")
    empty = pd.DataFrame()
    fallback = pd.DataFrame(
        [{"open": 20.0, "high": 22.0, "low": 19.0, "close": 21.0, "volume": 800.0}],
        index=pd.date_range("2026-01-01", periods=1, tz="UTC"),
    )
    monkeypatch.setattr(source_router._yahoo, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._stooq, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._alpha_vantage, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._finnhub, "fetch_ohlcv", MagicMock(return_value=fallback))
    monkeypatch.setattr(source_router._twelvedata, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(
        source_router,
        "tool_capabilities",
        lambda: [
            {"name": "yfinance", "enabled": True},
            {"name": "alpha-vantage", "enabled": True},
            {"name": "finnhub-python", "enabled": True},
            {"name": "twelvedata", "enabled": True},
            {"name": "ccxt", "enabled": True},
        ],
    )

    result = source_router.fetch_ohlcv_with_metadata(
        {
            "internal_symbol": "US_EQ_TEST",
            "display_symbol": "TEST",
            "asset_type": "equity_us",
            "country": "US",
            "yahoo_symbol": "TEST",
        },
        date(2026, 1, 1),
        date(2026, 1, 2),
    )

    assert result.source == "finnhub"
    assert result.source_attempts[-1]["source"] == "finnhub"
    assert result.source_attempts[-1]["status"] == "success"


def test_source_router_crypto_uses_twelvedata_when_ccxt_finnhub_unavailable(monkeypatch):
    monkeypatch.setattr(source_router.settings, "app_env", "local")
    fallback = pd.DataFrame(
        [{"open": 2.0, "high": 2.5, "low": 1.8, "close": 2.2, "volume": 1200.0}],
        index=pd.date_range("2026-01-01", periods=1, tz="UTC"),
    )

    monkeypatch.setattr(source_router._finnhub, "fetch_ohlcv", MagicMock(return_value=pd.DataFrame()))
    monkeypatch.setattr(source_router._twelvedata, "fetch_ohlcv", MagicMock(return_value=fallback))
    monkeypatch.setattr(source_router._yahoo, "fetch_ohlcv", MagicMock(return_value=pd.DataFrame()))
    monkeypatch.setattr(
        source_router,
        "tool_capabilities",
        lambda: [
            {"name": "ccxt", "enabled": False},
            {"name": "finnhub-python", "enabled": True},
            {"name": "twelvedata", "enabled": True},
            {"name": "yfinance", "enabled": True},
        ],
    )

    result = source_router.fetch_ohlcv_with_metadata(
        {
            "internal_symbol": "CRYPTO_BTC",
            "asset_type": "crypto",
            "ccxt_symbol": "BTC/USDT",
            "yahoo_symbol": "BTC-USD",
        },
        date(2026, 1, 1),
        date(2026, 1, 2),
    )

    assert result.source == "twelvedata"
    assert any(
        attempt["source"] == "ccxt" and attempt["status"] == "skipped"
        for attempt in result.source_attempts
    )
    assert result.source_attempts[-1]["source"] == "twelvedata"
    assert result.source_attempts[-1]["status"] == "success"


def test_source_router_us_falls_back_to_polygon_after_finnhub_twelvedata_empty(monkeypatch):
    monkeypatch.setattr(source_router.settings, "app_env", "local")
    empty = pd.DataFrame()
    fallback = pd.DataFrame(
        [{"open": 30.0, "high": 31.5, "low": 29.0, "close": 31.0, "volume": 900.0}],
        index=pd.date_range("2026-01-01", periods=1, tz="UTC"),
    )
    monkeypatch.setattr(source_router._yahoo, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._stooq, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._alpha_vantage, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._finnhub, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._twelvedata, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._polygon, "fetch_ohlcv", MagicMock(return_value=fallback))
    monkeypatch.setattr(source_router._tiingo, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._eodhd, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(
        source_router,
        "tool_capabilities",
        lambda: [
            {"name": "yfinance", "enabled": True},
            {"name": "alpha-vantage", "enabled": True},
            {"name": "finnhub-python", "enabled": True},
            {"name": "twelvedata", "enabled": True},
            {"name": "polygon-api-client", "enabled": True},
            {"name": "tiingo", "enabled": True},
            {"name": "eodhd", "enabled": True},
            {"name": "ccxt", "enabled": True},
        ],
    )

    result = source_router.fetch_ohlcv_with_metadata(
        {
            "internal_symbol": "US_EQ_TEST",
            "display_symbol": "TEST",
            "asset_type": "equity_us",
            "country": "US",
            "yahoo_symbol": "TEST",
        },
        date(2026, 1, 1),
        date(2026, 1, 2),
    )

    assert result.source == "polygon"
    assert result.source_attempts[-1]["source"] == "polygon"
    assert result.source_attempts[-1]["status"] == "success"


def test_source_router_us_falls_back_to_tiingo_after_polygon_empty(monkeypatch):
    monkeypatch.setattr(source_router.settings, "app_env", "local")
    empty = pd.DataFrame()
    fallback = pd.DataFrame(
        [{"open": 40.0, "high": 42.0, "low": 39.0, "close": 41.0, "volume": 1000.0}],
        index=pd.date_range("2026-01-01", periods=1, tz="UTC"),
    )
    monkeypatch.setattr(source_router._yahoo, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._stooq, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._alpha_vantage, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._finnhub, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._twelvedata, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._polygon, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._tiingo, "fetch_ohlcv", MagicMock(return_value=fallback))
    monkeypatch.setattr(source_router._eodhd, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(
        source_router,
        "tool_capabilities",
        lambda: [
            {"name": "yfinance", "enabled": True},
            {"name": "alpha-vantage", "enabled": True},
            {"name": "finnhub-python", "enabled": True},
            {"name": "twelvedata", "enabled": True},
            {"name": "polygon-api-client", "enabled": True},
            {"name": "tiingo", "enabled": True},
            {"name": "eodhd", "enabled": True},
            {"name": "ccxt", "enabled": True},
        ],
    )

    result = source_router.fetch_ohlcv_with_metadata(
        {
            "internal_symbol": "US_EQ_TEST",
            "display_symbol": "TEST",
            "asset_type": "equity_us",
            "country": "US",
            "yahoo_symbol": "TEST",
        },
        date(2026, 1, 1),
        date(2026, 1, 2),
    )

    assert result.source == "tiingo"
    assert result.source_attempts[-1]["source"] == "tiingo"
    assert result.source_attempts[-1]["status"] == "success"


def test_source_router_us_falls_back_to_eodhd_after_tiingo_empty(monkeypatch):
    monkeypatch.setattr(source_router.settings, "app_env", "local")
    empty = pd.DataFrame()
    fallback = pd.DataFrame(
        [{"open": 50.0, "high": 53.0, "low": 49.5, "close": 52.5, "volume": 1100.0}],
        index=pd.date_range("2026-01-01", periods=1, tz="UTC"),
    )
    monkeypatch.setattr(source_router._yahoo, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._stooq, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._alpha_vantage, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._finnhub, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._twelvedata, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._polygon, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._tiingo, "fetch_ohlcv", MagicMock(return_value=empty))
    monkeypatch.setattr(source_router._eodhd, "fetch_ohlcv", MagicMock(return_value=fallback))
    monkeypatch.setattr(
        source_router,
        "tool_capabilities",
        lambda: [
            {"name": "yfinance", "enabled": True},
            {"name": "alpha-vantage", "enabled": True},
            {"name": "finnhub-python", "enabled": True},
            {"name": "twelvedata", "enabled": True},
            {"name": "polygon-api-client", "enabled": True},
            {"name": "tiingo", "enabled": True},
            {"name": "eodhd", "enabled": True},
            {"name": "ccxt", "enabled": True},
        ],
    )

    result = source_router.fetch_ohlcv_with_metadata(
        {
            "internal_symbol": "US_EQ_TEST",
            "display_symbol": "TEST",
            "asset_type": "equity_us",
            "country": "US",
            "yahoo_symbol": "TEST",
        },
        date(2026, 1, 1),
        date(2026, 1, 2),
    )

    assert result.source == "eodhd"
    assert result.source_attempts[-1]["source"] == "eodhd"
    assert result.source_attempts[-1]["status"] == "success"
