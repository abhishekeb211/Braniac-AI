"""
AssetResolver — translates any user-facing symbol into an internal_symbol.

Resolution order:
  1. Direct internal_symbol match  (e.g. "CRYPTO_BTC_USDT")
  2. Display symbol match          (e.g. "BTC/USDT", "RELIANCE", "AAPL")
  3. Yahoo Finance symbol match    (e.g. "RELIANCE.NS", "^NSEI")
  4. CCXT symbol match             (e.g. "BTC/USDT")

Raises AssetNotFoundError if no match is found.
"""

from __future__ import annotations

from market_ai.data.assets import symbol_registry as reg


class AssetNotFoundError(Exception):
    pass


def resolve(symbol: str) -> str:
    """
    Resolve any symbol string to its canonical internal_symbol.

    Parameters
    ----------
    symbol : str
        Any of: internal_symbol, display_symbol, yahoo_symbol, ccxt_symbol.

    Returns
    -------
    str
        The canonical internal_symbol (e.g. "INDIA_EQ_RELIANCE").

    Raises
    ------
    AssetNotFoundError
        If the symbol cannot be resolved against the registry.
    """
    if not symbol or not isinstance(symbol, str):
        raise AssetNotFoundError(f"Invalid symbol: {symbol!r}")

    cleaned = symbol.strip()

    # 1. Internal symbol
    record = reg.get_by_internal(cleaned)
    if record:
        return record["internal_symbol"]

    # 2. Display symbol (case-insensitive)
    record = reg.get_by_display(cleaned)
    if record:
        return record["internal_symbol"]

    # 3. Yahoo symbol (exact match e.g. "RELIANCE.NS", "^NSEI")
    record = reg.get_by_yahoo(cleaned)
    if record:
        return record["internal_symbol"]

    # 4. CCXT symbol (e.g. "BTC/USDT")
    record = reg.get_by_ccxt(cleaned)
    if record:
        return record["internal_symbol"]

    raise AssetNotFoundError(
        f"Symbol {symbol!r} is not registered. "
        "Use POST /api/v1/assets/register to add it first."
    )


def resolve_to_record(symbol: str) -> reg.AssetRecord:
    """Resolve a symbol and return the full AssetRecord."""
    internal = resolve(symbol)
    record = reg.get_by_internal(internal)
    if record is None:
        raise AssetNotFoundError(f"Registered symbol {internal!r} missing from registry")
    return record
