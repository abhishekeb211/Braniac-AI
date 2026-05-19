from datetime import datetime
from decimal import Decimal
from unittest import mock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import Asset, OhlcvBar
from services.api.routers.assets import get_market_overview


@pytest.mark.asyncio
async def test_get_market_overview_returns_dashboard_widgets():
    db = mock.AsyncMock(spec=AsyncSession)

    asset_a = mock.MagicMock(spec=Asset)
    asset_a.id = 1
    asset_a.internal_symbol = "US_EQ_AAPL"
    asset_a.display_symbol = "AAPL"
    asset_a.asset_type = "equity_us"
    asset_a.sector = "Technology"

    asset_b = mock.MagicMock(spec=Asset)
    asset_b.id = 2
    asset_b.internal_symbol = "US_EQ_TSLA"
    asset_b.display_symbol = "TSLA"
    asset_b.asset_type = "equity_us"
    asset_b.sector = "Automotive"

    assets_res = mock.MagicMock()
    assets_res.scalars.return_value.all.return_value = [asset_a, asset_b]

    bar_a_latest = mock.MagicMock(spec=OhlcvBar)
    bar_a_latest.close = Decimal("110.0")
    bar_a_latest.volume = Decimal("1500000")
    bar_a_latest.high = Decimal("111.5")
    bar_a_latest.low = Decimal("108.0")

    bar_a_prev = mock.MagicMock(spec=OhlcvBar)
    bar_a_prev.close = Decimal("100.0")
    bar_a_prev.volume = Decimal("1400000")

    bar_b_latest = mock.MagicMock(spec=OhlcvBar)
    bar_b_latest.close = Decimal("90.0")
    bar_b_latest.volume = Decimal("2500000")
    bar_b_latest.high = Decimal("92.0")
    bar_b_latest.low = Decimal("88.5")

    bar_b_prev = mock.MagicMock(spec=OhlcvBar)
    bar_b_prev.close = Decimal("100.0")
    bar_b_prev.volume = Decimal("2000000")

    bar_a_res = mock.MagicMock()
    bar_a_res.scalars.return_value.all.return_value = [bar_a_latest, bar_a_prev]

    bar_b_res = mock.MagicMock()
    bar_b_res.scalars.return_value.all.return_value = [bar_b_latest, bar_b_prev]

    db.execute.side_effect = [assets_res, bar_a_res, bar_b_res]

    overview = await get_market_overview(db=db)

    assert overview["market_health"]["total_assets"] == 2
    assert len(overview["top_gainers"]) == 2
    assert overview["top_gainers"][0]["internal_symbol"] == "US_EQ_AAPL"
    assert overview["top_losers"][0]["internal_symbol"] == "US_EQ_TSLA"
    assert overview["most_active_by_volume"][0]["internal_symbol"] == "US_EQ_TSLA"
    assert overview["sector_movers"][0]["sector"] in {"Technology", "Automotive"}
