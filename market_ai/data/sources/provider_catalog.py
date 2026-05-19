"""
Phase-mapped catalog for external market tooling used by StockAI.

This module converts documentation-only provider lists into a machine-readable
catalog that can drive phased implementation, audits, and installer presets.
"""

from __future__ import annotations

import importlib.util
from dataclasses import asdict
from dataclasses import dataclass
from typing import Literal

from config.settings import Settings, get_settings


ToolCategory = Literal[
    "data_collection",
    "storage",
    "technical_analysis",
    "backtesting",
    "ml_patterns",
    "visualization",
]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    category: ToolCategory
    install: str
    market: str
    phase: int
    description: str
    delay: str = "n/a"
    free_tier: str = "n/a"


def tool_catalog() -> list[ToolSpec]:
    """Return the consolidated 40+ tool catalog mapped to rollout phases."""
    return [
        ToolSpec("yfinance", "data_collection", "pip install yfinance", "us+india", 47, "Yahoo Finance wrapper", "~15 min", "unlimited"),
        ToolSpec("alpha-vantage", "data_collection", "pip install alpha-vantage", "us", 47, "US market + indicators", "real-time", "500/day"),
        ToolSpec("finnhub-python", "data_collection", "pip install finnhub-python", "us+crypto", 47, "Realtime market + sentiment", "real-time", "60/min"),
        ToolSpec("polygon-api-client", "data_collection", "pip install polygon-api-client", "us", 47, "Professional US market data", "15 min", "5/min"),
        ToolSpec("tiingo", "data_collection", "pip install tiingo", "us", 47, "Validated EOD + news", "eod", "1k/day"),
        ToolSpec("twelvedata", "data_collection", "pip install twelvedata", "multi-asset", 47, "Multi-asset feed + indicators", "varies", "800/day"),
        ToolSpec("eodhd", "data_collection", "pip install eodhd", "global", 47, "EOD historical source", "15-20 min", "20/day"),
        ToolSpec("alpaca-py", "data_collection", "pip install alpaca-py", "us", 47, "Broker-grade market data", "real-time", "unlimited us"),
        ToolSpec("ib_insync", "data_collection", "pip install ib_insync", "us+india", 47, "Interactive Brokers integration", "live/delayed", "with account"),
        ToolSpec("pandas-datareader", "data_collection", "pip install pandas-datareader", "multi-source", 47, "Unified market/fred wrappers", "varies", "varies"),
        ToolSpec("nsetools", "data_collection", "pip install nsetools", "india", 47, "NSE quote scraper", "live", "unlimited"),
        ToolSpec("indian-stock-market", "data_collection", "pip install indian-stock-market", "india", 47, "Enhanced NSE/BSE fetches", "live", "unlimited"),
        ToolSpec("requests", "data_collection", "pip install requests", "india", 47, "Unofficial REST adapters", "~15 min", "unlimited"),
        ToolSpec("ccxt", "data_collection", "pip install ccxt", "crypto", 47, "Unified exchange API", "exchange-native", "varies"),
        ToolSpec("ccxt[async]", "data_collection", "pip install ccxt[async]", "crypto", 47, "Async exchange fetches", "exchange-native", "varies"),
        ToolSpec("orjson", "data_collection", "pip install orjson", "crypto", 47, "Fast JSON parsing accelerator", "n/a", "open-source"),
        ToolSpec("coincurve", "data_collection", "pip install coincurve", "crypto", 47, "ECDSA signing accelerator", "n/a", "open-source"),
        ToolSpec("sqlite3", "storage", "builtin", "all", 48, "Embedded ACID store"),
        ToolSpec("timescaledb", "storage", "docker image", "all", 48, "Hypertables and time-series compression"),
        ToolSpec("psycopg2-binary", "storage", "pip install psycopg2-binary", "all", 48, "PostgreSQL client"),
        ToolSpec("duckdb", "storage", "pip install duckdb", "all", 48, "In-process analytics DB"),
        ToolSpec("influxdb-client", "storage", "pip install influxdb-client", "all", 48, "Metrics/time-series ingest"),
        ToolSpec("pyarrow", "storage", "pip install pyarrow", "all", 48, "Parquet and Feather IO"),
        ToolSpec("h5py", "storage", "pip install h5py", "all", 48, "HDF5 datasets"),
        ToolSpec("zarr", "storage", "pip install zarr", "all", 48, "Chunked cloud-native arrays"),
        ToolSpec("TA-Lib", "technical_analysis", "pip install TA-Lib", "all", 49, "Industry-standard indicators + patterns"),
        ToolSpec("talib-binary", "technical_analysis", "pip install talib-binary", "all", 49, "Prebuilt TA-Lib wheels"),
        ToolSpec("pandas-ta", "technical_analysis", "pip install pandas-ta", "all", 49, "DataFrame-native indicators"),
        ToolSpec("pandas-ta-classic", "technical_analysis", "pip install pandas-ta-classic", "all", 49, "Extended indicator/pattern pack"),
        ToolSpec("ta", "technical_analysis", "pip install ta", "all", 49, "Lightweight pure Python TA"),
        ToolSpec("vectorbt", "backtesting", "pip install vectorbt", "all", 49, "Vectorized research backtesting"),
        ToolSpec("backtrader", "backtesting", "pip install backtrader", "all", 49, "Event-driven strategy simulation"),
        ToolSpec("zipline-reloaded", "backtesting", "pip install zipline-reloaded", "all", 49, "Quantopian-style workflow"),
        ToolSpec("bt", "backtesting", "pip install bt", "all", 49, "Portfolio-level backtesting"),
        ToolSpec("backtesting", "backtesting", "pip install backtesting", "all", 49, "Lightweight strategy harness"),
        ToolSpec("quantconnect", "backtesting", "pip install quantconnect", "all", 49, "Cloud/local LEAN integration"),
        ToolSpec("scikit-learn", "ml_patterns", "pip install scikit-learn", "all", 50, "ML pipelines and clustering"),
        ToolSpec("statsmodels", "ml_patterns", "pip install statsmodels", "all", 50, "Time-series statistics and ARIMA"),
        ToolSpec("tsfresh", "ml_patterns", "pip install tsfresh", "all", 50, "Automated feature extraction"),
        ToolSpec("mlfinlab", "ml_patterns", "pip install mlfinlab", "all", 50, "Financial ML techniques"),
        ToolSpec("pycaret", "ml_patterns", "pip install pycaret", "all", 50, "Low-code ML experiment engine"),
        ToolSpec("prophet", "ml_patterns", "pip install prophet", "all", 50, "Seasonality/trend forecasting"),
        ToolSpec("plotly", "visualization", "pip install plotly", "all", 50, "Interactive charting"),
        ToolSpec("mplfinance", "visualization", "pip install mplfinance", "all", 50, "Publication candlestick charts"),
        ToolSpec("bokeh", "visualization", "pip install bokeh", "all", 50, "Interactive dashboards"),
        ToolSpec("streamlit", "visualization", "pip install streamlit", "all", 50, "Rapid dashboard prototyping"),
        ToolSpec("dash", "visualization", "pip install dash", "all", 50, "Production analytical web apps"),
        ToolSpec("hvplot", "visualization", "pip install hvplot", "all", 50, "High-level plotting API"),
        ToolSpec("panel", "visualization", "pip install panel", "all", 50, "Composable analytical app layouts"),
    ]


def tools_by_phase(phase: int) -> list[ToolSpec]:
    return [tool for tool in tool_catalog() if tool.phase == phase]


def tools_by_category(category: ToolCategory) -> list[ToolSpec]:
    return [tool for tool in tool_catalog() if tool.category == category]


def architecture_recommendations() -> dict[str, str]:
    return {
        "personal": "yfinance/nsetools/ccxt -> duckdb -> pandas-ta -> vectorbt -> streamlit",
        "serious": "alpha_vantage/finnhub -> timescaledb -> pandas-ta -> vectorbt/backtrader -> dash",
        "production": "ibkr/ccxt websocket -> timescaledb+influxdb -> pandas-ta+mlfinlab -> backtrader/lean -> custom",
    }


def quick_install_profiles() -> dict[str, str]:
    return {
        "just_start": "pip install yfinance pandas-ta vectorbt plotly",
        "india_live": "pip install nsetools indian-stock-market pandas-ta",
        "crypto": "pip install ccxt pandas-ta vectorbt",
        "us_real_time": "pip install alpaca-py pandas-ta vectorbt plotly",
        "backtesting": "pip install backtrader zipline-reloaded vectorbt bt backtesting",
        "ml_patterns": "pip install scikit-learn statsmodels tsfresh mlfinlab pycaret prophet",
        "production": "pip install psycopg2-binary duckdb pyarrow influxdb-client",
        "visualization": "pip install plotly mplfinance bokeh streamlit dash hvplot panel",
    }


_MODULE_BY_TOOL = {
    "alpha-vantage": "alpha_vantage",
    "alpaca-py": "alpaca",
    "backtesting": "backtesting",
    "ccxt": "ccxt",
    "ccxt[async]": "ccxt",
    "coincurve": "coincurve",
    "dash": "dash",
    "duckdb": "duckdb",
    "eodhd": "eodhd",
    "finnhub-python": "finnhub",
    "h5py": "h5py",
    "hvplot": "hvplot",
    "ib_insync": "ib_insync",
    "indian-stock-market": "indian_stock_market",
    "influxdb-client": "influxdb_client",
    "mlfinlab": "mlfinlab",
    "mplfinance": "mplfinance",
    "orjson": "orjson",
    "pandas-datareader": "pandas_datareader",
    "pandas-ta": "pandas_ta",
    "pandas-ta-classic": "pandas_ta_classic",
    "panel": "panel",
    "plotly": "plotly",
    "polygon-api-client": "polygon",
    "prophet": "prophet",
    "psycopg2-binary": "psycopg2",
    "pyarrow": "pyarrow",
    "pycaret": "pycaret",
    "quantconnect": "quantconnect",
    "requests": "requests",
    "scikit-learn": "sklearn",
    "statsmodels": "statsmodels",
    "streamlit": "streamlit",
    "ta": "ta",
    "TA-Lib": "talib",
    "talib-binary": "talib",
    "tiingo": "tiingo",
    "tsfresh": "tsfresh",
    "twelvedata": "twelvedata",
    "vectorbt": "vectorbt",
    "yfinance": "yfinance",
    "zarr": "zarr",
    "zipline-reloaded": "zipline",
}

_REQUIRED_CREDENTIALS_BY_TOOL = {
    "alpha-vantage": ["alpha_vantage_api_key"],
    "alpaca-py": ["alpaca_api_key", "alpaca_secret_key"],
    "eodhd": ["eodhd_api_key"],
    "finnhub-python": ["finnhub_api_key"],
    "ib_insync": ["ibkr_account_id"],
    "polygon-api-client": ["polygon_api_key"],
    "tiingo": ["tiingo_api_key"],
    "twelvedata": ["twelvedata_api_key"],
}

_ADMIN_DISABLED_TOOLS: set[str] = set()


def _is_package_available(module_name: str | None) -> bool:
    if not module_name:
        return True
    return importlib.util.find_spec(module_name) is not None


def _is_tool_configured(tool_name: str, settings: Settings) -> bool:
    required_fields = _REQUIRED_CREDENTIALS_BY_TOOL.get(tool_name, [])
    return all(bool(getattr(settings, field, "")) for field in required_fields)


def _known_tool_names() -> set[str]:
    return {tool.name for tool in tool_catalog()}


def disable_tool(tool_name: str) -> None:
    """Administratively disable a tool without changing credential/package readiness."""
    if tool_name not in _known_tool_names():
        raise ValueError(f"Unknown provider: {tool_name}")
    _ADMIN_DISABLED_TOOLS.add(tool_name)


def enable_tool(tool_name: str) -> None:
    """Remove administrative disable and restore normal capability evaluation."""
    if tool_name not in _known_tool_names():
        raise ValueError(f"Unknown provider: {tool_name}")
    _ADMIN_DISABLED_TOOLS.discard(tool_name)


def administratively_disabled_tools() -> list[str]:
    """Return deterministic list of admin-disabled providers for API responses."""
    return sorted(_ADMIN_DISABLED_TOOLS)


def reset_administrative_overrides() -> None:
    """Test helper to reset in-memory administrative provider state."""
    _ADMIN_DISABLED_TOOLS.clear()


def tool_capabilities(settings: Settings | None = None) -> list[dict[str, object]]:
    """Return provider capability matrix with package and credential readiness."""
    resolved_settings = settings or get_settings()
    capabilities: list[dict[str, object]] = []
    for tool in tool_catalog():
        module_name = _MODULE_BY_TOOL.get(tool.name)
        package_available = _is_package_available(module_name)
        configured = _is_tool_configured(tool.name, resolved_settings)
        requires_credentials = tool.name in _REQUIRED_CREDENTIALS_BY_TOOL
        base_enabled = package_available and (configured if requires_credentials else True)
        administratively_disabled = tool.name in _ADMIN_DISABLED_TOOLS
        enabled = base_enabled and not administratively_disabled
        capabilities.append(
            {
                **asdict(tool),
                "module": module_name,
                "package_available": package_available,
                "requires_credentials": requires_credentials,
                "configured": configured,
                "base_enabled": base_enabled,
                "administratively_disabled": administratively_disabled,
                "enabled": enabled,
            }
        )
    return capabilities


def capability_summary(capabilities: list[dict[str, object]] | None = None) -> dict[str, int]:
    """Return aggregate counts for capability health."""
    caps = capabilities or tool_capabilities()
    return {
        "total": len(caps),
        "enabled": sum(1 for cap in caps if bool(cap.get("enabled"))),
        "missing_package": sum(1 for cap in caps if not bool(cap.get("package_available"))),
        "missing_credentials": sum(
            1
            for cap in caps
            if bool(cap.get("requires_credentials")) and not bool(cap.get("configured"))
        ),
    }
