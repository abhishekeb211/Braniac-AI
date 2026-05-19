from datetime import date, datetime, timezone
from decimal import Decimal
from unittest import mock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import Asset, OptionChainSnapshot
from market_ai.derivatives.options_chain import OptionQuote, calculate_max_pain, calculate_pcr, classify_moneyness, summarize_chain
from services.api.routers import options
from services.api.routers.options import OptionSnapshotIngestRequest, get_option_chain, ingest_option_snapshot


def test_options_chain_pcr_max_pain_and_moneyness():
    quotes = [
        OptionQuote(strike_price=Decimal("100"), option_type="call", open_interest=Decimal("10"), expiry=date(2026, 5, 28)),
        OptionQuote(strike_price=Decimal("100"), option_type="put", open_interest=Decimal("30"), expiry=date(2026, 5, 28)),
        OptionQuote(strike_price=Decimal("110"), option_type="call", open_interest=Decimal("20"), expiry=date(2026, 5, 28)),
        OptionQuote(strike_price=Decimal("110"), option_type="put", open_interest=Decimal("10"), expiry=date(2026, 5, 28)),
    ]

    assert calculate_pcr(quotes) == 1.333333
    assert calculate_max_pain(quotes) == Decimal("100")
    assert classify_moneyness(quotes[0], Decimal("105")) == "ITM"
    assert classify_moneyness(quotes[3], Decimal("105")) == "ITM"
    summary = summarize_chain(quotes, Decimal("105"))
    assert summary["atm_strike"] == 100.0
    assert summary["strike_count"] == 2


@pytest.mark.asyncio
async def test_ingest_option_snapshot_persists_internal_source():
    db = mock.AsyncMock(spec=AsyncSession)
    underlying = Asset(id=1, internal_symbol="INDEX_NIFTY50", display_symbol="NIFTY 50", asset_type="index")

    asset_res = mock.MagicMock()
    asset_res.scalar_one_or_none.return_value = underlying
    db.execute.return_value = asset_res

    def assign_id(obj):
        if isinstance(obj, OptionChainSnapshot):
            obj.id = 91

    db.add.side_effect = assign_id

    with mock.patch.object(options, "resolve_to_record", return_value={"internal_symbol": "INDEX_NIFTY50"}):
        result = await ingest_option_snapshot(
            OptionSnapshotIngestRequest(
                underlying_symbol="NIFTY",
                expiry=date(2026, 5, 28),
                strike_price=22000,
                option_type="call",
                last_price=125.5,
                bid=125.0,
                ask=126.0,
                volume=1000,
                open_interest=5000,
                underlying_price=22100,
            ),
            db=db,
        )

    assert result["snapshot_id"] == 91
    added = db.add.call_args.args[0]
    assert isinstance(added, OptionChainSnapshot)
    assert added.data_source == "internal"
    db.commit.assert_awaited()


@pytest.mark.asyncio
async def test_get_option_chain_returns_greeks_oi_iv_and_liquidity_flags():
    db = mock.AsyncMock(spec=AsyncSession)
    underlying = Asset(id=2, internal_symbol="INDEX_NIFTY50", display_symbol="NIFTY 50", asset_type="index")

    asset_res = mock.MagicMock()
    asset_res.scalar_one_or_none.return_value = underlying

    call = OptionChainSnapshot(
        id=1,
        underlying_asset_id=2,
        underlying_symbol="INDEX_NIFTY50",
        expiry=date(2026, 5, 28),
        strike_price=Decimal("22000"),
        option_type="call",
        last_price=Decimal("120"),
        bid=Decimal("119"),
        ask=Decimal("121"),
        volume=Decimal("100"),
        open_interest=Decimal("500"),
        change_in_oi=Decimal("50"),
        implied_volatility=0.18,
        delta=0.55,
        gamma=0.01,
        theta=-2.5,
        vega=8.0,
        rho=1.2,
        underlying_price=Decimal("22100"),
        snapshot_at=datetime(2026, 5, 17, tzinfo=timezone.utc),
    )
    put = OptionChainSnapshot(
        id=2,
        underlying_asset_id=2,
        underlying_symbol="INDEX_NIFTY50",
        expiry=date(2026, 5, 28),
        strike_price=Decimal("22000"),
        option_type="put",
        last_price=Decimal("80"),
        bid=Decimal("70"),
        ask=Decimal("90"),
        volume=Decimal("0"),
        open_interest=Decimal("400"),
        change_in_oi=Decimal("-20"),
        implied_volatility=0.2,
        underlying_price=Decimal("22100"),
        snapshot_at=datetime(2026, 5, 17, tzinfo=timezone.utc),
    )

    snapshot_res = mock.MagicMock()
    snapshot_res.scalars.return_value.all.return_value = [call, put]
    db.execute.side_effect = [asset_res, snapshot_res]

    with mock.patch.object(options, "resolve_to_record", return_value={"internal_symbol": "INDEX_NIFTY50"}):
        chain = await get_option_chain("NIFTY", db=db)

    assert chain.summary["pcr"] == 0.8
    assert chain.quotes[0].delta == 0.55
    assert chain.quotes[0].moneyness == "ITM"
    assert chain.quotes[1].liquidity_warning is True

