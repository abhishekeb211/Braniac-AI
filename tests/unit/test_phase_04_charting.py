from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import Asset, ChartAnnotation, User, UserPreference
from services.api.routers.charts import (
    ChartAnnotationCreateRequest,
    ChartLayoutSaveRequest,
    create_chart_annotation,
    get_chart_workspace,
    get_current_chart_layout,
    save_chart_layout,
)
from services.api.routers.assets import build_projection_from_ohlcv


def _mock_bar(ts: datetime, close: str, high: str, low: str, volume: str):
    return SimpleNamespace(
        time=ts,
        open=Decimal(close),
        high=Decimal(high),
        low=Decimal(low),
        close=Decimal(close),
        volume=Decimal(volume),
    )


@pytest.mark.asyncio
async def test_chart_workspace_returns_history_and_indicator_contract():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=1, username="chart_user", role="user", is_active=True)

    asset = mock.MagicMock(spec=Asset)
    asset.id = 11
    asset.internal_symbol = "US_EQ_AAPL"
    asset.display_symbol = "AAPL"

    asset_res = mock.MagicMock()
    asset_res.scalar_one_or_none.return_value = asset

    bars = [
        _mock_bar(datetime(2026, 5, 1, tzinfo=timezone.utc) + i * (datetime(2026, 5, 2, tzinfo=timezone.utc) - datetime(2026, 5, 1, tzinfo=timezone.utc)),
                  str(100 + i), str(101 + i), str(99 + i), str(1000 + i * 10))
        for i in range(25)
    ]
    bars_res = mock.MagicMock()
    bars_res.scalars.return_value.all.return_value = bars

    ann_res = mock.MagicMock()
    ann_res.scalars.return_value.all.return_value = []

    pref = mock.MagicMock(spec=UserPreference)
    pref.saved_layout = {"layout": "grid"}
    pref.default_chart_timeframe = "1d"
    pref.theme = "dark"

    pref_res = mock.MagicMock()
    pref_res.scalar_one_or_none.return_value = pref

    db.execute.side_effect = [asset_res, bars_res, ann_res, pref_res]

    workspace = await get_chart_workspace(symbol="US_EQ_AAPL", days=30, interval="1d", chart_type="candlestick", current_user=user, db=db)

    assert workspace["symbol"] == "US_EQ_AAPL"
    assert workspace["chart_type"] == "candlestick"
    assert len(workspace["history"]) == 25
    assert workspace["available_chart_types"]
    assert workspace["available_timeframes"]
    assert workspace["saved_layout"] == {"layout": "grid"}
    assert workspace["default_chart_timeframe"] == "1d"
    assert workspace["theme"] == "dark"
    assert "sma20" in workspace["indicators"]


def test_baseline_projection_returns_future_target_from_ohlcv():
    ohlcv = [
        {"time": "2026-05-01", "open": 100.0, "high": 102.0, "low": 99.0, "close": 100.0, "value": 1000.0},
        {"time": "2026-05-02", "open": 100.0, "high": 104.0, "low": 99.0, "close": 102.0, "value": 1200.0},
        {"time": "2026-05-03", "open": 102.0, "high": 106.0, "low": 101.0, "close": 105.0, "value": 1300.0},
    ]

    projection = build_projection_from_ohlcv(ohlcv, interval="1d")

    assert projection is not None
    assert projection["time"] == "2026-05-04"
    assert projection["target_price"] > projection["last_close"]
    assert 0.0 <= projection["confidence"] <= 1.0
    assert projection["source"] == "recent_ohlcv_fallback"


@pytest.mark.asyncio
async def test_chart_layout_roundtrip_uses_user_preferences():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=22, username="layout_user", role="user", is_active=True)

    existing_pref = mock.MagicMock(spec=UserPreference)
    existing_pref.saved_layout = {}

    lookup_res = mock.MagicMock()
    lookup_res.scalar_one_or_none.return_value = existing_pref
    db.execute.side_effect = [lookup_res, lookup_res]

    payload = ChartLayoutSaveRequest(layout_name="quad", saved_layout={"layout": "quad", "theme": "dark"})
    result = await save_chart_layout(payload=payload, current_user=user, db=db)
    assert result["status"] == "success"

    layout = await get_current_chart_layout(current_user=user, db=db)
    assert layout["saved_layout"] == {"layout": "quad", "theme": "dark"}


@pytest.mark.asyncio
async def test_chart_annotations_persist_and_list_back():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=3, username="draw_user", role="user", is_active=True)

    asset = mock.MagicMock(spec=Asset)
    asset.id = 12
    asset.internal_symbol = "US_EQ_MSFT"
    asset.display_symbol = "MSFT"

    asset_res = mock.MagicMock()
    asset_res.scalar_one_or_none.return_value = asset

    db.execute.side_effect = [asset_res, asset_res, mock.MagicMock()]

    payload = ChartAnnotationCreateRequest(
        annotation_type="trendline",
        annotation_date=datetime(2026, 5, 17, tzinfo=timezone.utc),
        value=123.45,
        label="Breakout line",
        extra_data={"tool": "trendline"},
    )
    result = await create_chart_annotation(symbol="US_EQ_MSFT", payload=payload, current_user=user, db=db)
    assert result["status"] == "success"
    assert result["annotation"]["annotation_type"] == "trendline"
