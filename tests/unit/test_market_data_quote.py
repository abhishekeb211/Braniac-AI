from services.api.routers.market_data import _estimate_l1


def test_estimate_l1_returns_valid_spread_and_depth():
    bid, ask, bid_qty, ask_qty = _estimate_l1(last_price=100.0, volume=5000.0)

    assert bid < ask
    assert round((ask + bid) / 2, 6) == 100.0
    assert bid_qty > 0
    assert ask_qty > 0
