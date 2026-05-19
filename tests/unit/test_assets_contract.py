from datetime import date

from services.api.routers.assets import AssetRegisterRequest


def test_asset_register_request_accepts_instrument_master_fields():
    payload = AssetRegisterRequest(
        internal_symbol="OPT_NIFTY_24000_CE",
        display_symbol="NIFTY24JUN24000CE",
        asset_type="equity_india",
        exchange="NSE",
        currency="INR",
        lot_size=25,
        tick_size=0.05,
        expiry=date(2026, 6, 25),
        strike_price=24000.0,
        option_type="call",
        sector="Index Derivatives",
        index_membership="NIFTY50",
        trading_status="active",
    )

    assert payload.lot_size == 25
    assert payload.tick_size == 0.05
    assert payload.expiry == date(2026, 6, 25)
    assert payload.option_type == "call"
    assert payload.trading_status == "active"


def test_asset_register_request_defaults_trading_status():
    payload = AssetRegisterRequest(
        internal_symbol="US_EQ_AAPL",
        display_symbol="AAPL",
        asset_type="equity_us",
    )

    assert payload.trading_status == "active"
