from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from services.api.routers.portfolio import (
    WatchlistAddItemRequest,
    WatchlistCreateRequest,
    WatchlistItemResponse,
    WatchlistRenameRequest,
    WatchlistReorderRequest,
    WatchlistResponse,
)


def test_watchlist_create_request_defaults():
    payload = WatchlistCreateRequest(name="Core Holdings")

    assert payload.user_id is None
    assert payload.is_default is False
    assert payload.cloud_sync_enabled is True


def test_watchlist_rename_requires_non_empty_name():
    with pytest.raises(ValidationError):
        WatchlistRenameRequest(name="")


def test_watchlist_add_item_requires_symbol():
    payload = WatchlistAddItemRequest(symbol="NSE:RELIANCE")
    assert payload.symbol == "NSE:RELIANCE"


def test_watchlist_reorder_contract_accepts_asset_id_list():
    payload = WatchlistReorderRequest(asset_ids=[11, 3, 29])
    assert payload.asset_ids == [11, 3, 29]


def test_watchlist_response_contains_watch_columns():
    now = datetime.now(timezone.utc)
    response = WatchlistResponse(
        id=7,
        user_id=1,
        name="Momentum",
        is_default=True,
        cloud_sync_enabled=True,
        created_at=now,
        updated_at=now,
        items=[
            WatchlistItemResponse(
                asset_id=99,
                internal_symbol="US_EQ_AAPL",
                display_symbol="AAPL",
                position=0,
                last_price=198.25,
                change=1.12,
                percentage_change=0.57,
                volume=1250000.0,
                day_high=199.1,
                day_low=196.8,
            )
        ],
    )

    assert response.items[0].last_price == 198.25
    assert response.items[0].percentage_change == 0.57
