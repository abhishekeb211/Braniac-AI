from datetime import datetime, timezone
from decimal import Decimal
from unittest import mock

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import Asset, OrderTicket, User, UserPreference
from services.api.routers import advanced_orders
from services.api.routers.advanced_orders import (
    BracketRequest,
    OneClickSettingsRequest,
    QuickActionRequest,
    SlicingRequest,
    create_bracket_workflow,
    execute_sliced_order,
    quick_buy,
    update_one_click_settings,
)


@pytest.mark.asyncio
async def test_update_one_click_settings_roundtrip_contract():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=41, username="oc_user", role="user", is_active=True)

    pref = mock.MagicMock(spec=UserPreference)
    pref.notification_preferences = {}

    res = mock.MagicMock()
    res.scalar_one_or_none.return_value = pref
    db.execute.return_value = res

    payload = OneClickSettingsRequest(
        enabled=True,
        default_quantity=5,
        default_order_type="market",
        confirmation_required=False,
    )

    result = await update_one_click_settings(payload=payload, current_user=user, db=db)
    assert result["enabled"] is True
    assert result["default_quantity"] == 5
    assert result["confirmation_required"] is False


@pytest.mark.asyncio
async def test_quick_buy_requires_enabled_one_click():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=42, username="quick_user", role="user", is_active=True)

    no_pref_res = mock.MagicMock()
    no_pref_res.scalar_one_or_none.return_value = None
    db.execute.return_value = no_pref_res

    with pytest.raises(HTTPException) as exc_info:
        await quick_buy(
            payload=QuickActionRequest(symbol="US_EQ_AAPL", quantity=1, market_price=180.0),
            current_user=user,
            db=db,
        )
    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_create_bracket_workflow_returns_rr_preview():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=77, username="bracket_user", role="user", is_active=True)

    asset = mock.MagicMock(spec=Asset)
    asset.id = 21
    asset.internal_symbol = "US_EQ_AAPL"
    asset.tick_size = Decimal("0.05")

    with (
        mock.patch.object(advanced_orders, "_load_asset", new=mock.AsyncMock(return_value=asset)),
        mock.patch.object(
            advanced_orders,
            "_create_order",
            new=mock.AsyncMock(
                side_effect=[
                    mock.MagicMock(spec=OrderTicket, id=1, status="EXECUTED"),
                    mock.MagicMock(spec=OrderTicket, id=2, status="PENDING"),
                    mock.MagicMock(spec=OrderTicket, id=3, status="PENDING"),
                ]
            ),
        ),
    ):
        result = await create_bracket_workflow(
            payload=BracketRequest(
                symbol="US_EQ_AAPL",
                side="BUY",
                quantity=10,
                entry_order_type="limit",
                entry_price=100.0,
                market_price=100.0,
                stop_loss=95.0,
                target=110.0,
                trailing_stop_loss=1.5,
            ),
            current_user=user,
            db=db,
        )

    assert "workflow_key" in result
    assert result["risk_reward_preview"]["rrr"] == 2.0


@pytest.mark.asyncio
async def test_slicing_reports_partial_failures_when_market_price_missing():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=55, username="slice_user", role="user", is_active=True)

    asset = mock.MagicMock(spec=Asset)
    asset.id = 90
    asset.internal_symbol = "US_EQ_MSFT"

    order_counter = {"id": 0}

    async def fake_create_order(**kwargs):
        order_counter["id"] += 1
        status = "EXECUTED" if kwargs["leg"].market_price is not None else "PENDING"
        order = mock.MagicMock(spec=OrderTicket)
        order.id = order_counter["id"]
        order.status = status
        order.quantity = kwargs["leg"].quantity
        order.side = kwargs["leg"].side
        order.average_price = Decimal(str(kwargs["leg"].market_price or 0))
        order.filled_quantity = kwargs["leg"].quantity if status == "EXECUTED" else 0
        order.remaining_quantity = 0 if status == "EXECUTED" else kwargs["leg"].quantity
        order.executed_at = datetime.now(timezone.utc) if status == "EXECUTED" else None
        return order

    with (
        mock.patch.object(advanced_orders, "_load_asset", new=mock.AsyncMock(return_value=asset)),
        mock.patch.object(advanced_orders, "_create_order", new=mock.AsyncMock(side_effect=fake_create_order)),
    ):
        result = await execute_sliced_order(
            payload=SlicingRequest(
                symbol="US_EQ_MSFT",
                side="BUY",
                total_quantity=10,
                slice_quantity=4,
                delay_seconds=0,
                order_type="market",
                market_prices=[101.0],
            ),
            current_user=user,
            db=db,
        )

    assert result["slices_total"] == 3
    assert result["slices_executed"] == 1
    assert result["slices_failed"] == 2
