"""
Unit tests — asset resolver.
"""

import pytest

from market_ai.data.assets.asset_resolver import resolve, resolve_to_record, AssetNotFoundError


@pytest.fixture
def resolver():
    """Return a simple namespace that delegates to the module-level functions."""
    class _Resolver:
        def resolve(self, symbol):
            return resolve(symbol)
        def resolve_to_record(self, symbol):
            return resolve_to_record(symbol)
    return _Resolver()


class TestResolve:
    def test_resolve_by_internal_symbol(self, resolver):
        internal = resolver.resolve("US_EQ_AAPL")
        assert internal == "US_EQ_AAPL"

    def test_resolve_by_display_name(self, resolver):
        internal = resolver.resolve("AAPL")
        assert internal == "US_EQ_AAPL"

    def test_resolve_by_yahoo_symbol(self, resolver):
        internal = resolver.resolve("AAPL")
        assert internal == "US_EQ_AAPL"

    def test_resolve_crypto_by_ccxt(self, resolver):
        internal = resolver.resolve("BTC/USDT")
        assert internal == "CRYPTO_BTC_USDT"

    def test_resolve_india_equity(self, resolver):
        internal = resolver.resolve("RELIANCE.NS")
        assert internal == "INDIA_EQ_RELIANCE"

    def test_resolve_unknown_raises(self, resolver):
        with pytest.raises(AssetNotFoundError):
            resolver.resolve("DOES_NOT_EXIST_XYZ")

    def test_resolve_to_record_returns_full_record(self, resolver):
        record = resolver.resolve_to_record("US_EQ_AAPL")
        assert record.get("display_symbol") is not None or record.get("internal_symbol") is not None
        assert record.get("asset_type") is not None

    def test_resolve_case_insensitive_internal(self, resolver):
        # Internal symbols are uppercase; exact match required
        with pytest.raises(AssetNotFoundError):
            resolver.resolve("us_eq_aapl")   # lowercase should not match
