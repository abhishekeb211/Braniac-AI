from datetime import date
from decimal import Decimal

from market_ai.portfolio.position_ledger import Fill, calculate_position


def test_position_ledger_partial_fill_long_realized_and_unrealized_pnl():
    fills = [
        Fill("US_EQ_AAPL", 1, "BUY", 10, Decimal("100"), trade_day=date(2026, 5, 16)),
        Fill("US_EQ_AAPL", 1, "SELL", 4, Decimal("110"), trade_day=date(2026, 5, 17)),
    ]

    position = calculate_position(fills, Decimal("112"), today=date(2026, 5, 17))

    assert position.net_quantity == 6
    assert position.average_price == Decimal("100.000000")
    assert position.realized_pnl == Decimal("40.000000")
    assert position.unrealized_pnl == Decimal("72.000000")
    assert position.day_pnl == Decimal("112.000000")


def test_position_ledger_flat_position_keeps_realized_pnl():
    fills = [
        Fill("US_EQ_MSFT", 2, "BUY", 5, Decimal("200")),
        Fill("US_EQ_MSFT", 2, "SELL", 5, Decimal("190")),
    ]

    position = calculate_position(fills, Decimal("195"))

    assert position.net_quantity == 0
    assert position.quantity == 0
    assert position.average_price == Decimal("0.000000")
    assert position.realized_pnl == Decimal("-50.000000")
    assert position.unrealized_pnl == Decimal("0.000000")


def test_position_ledger_short_position_pnl():
    fills = [
        Fill("US_EQ_TSLA", 3, "SELL", 8, Decimal("250")),
        Fill("US_EQ_TSLA", 3, "BUY", 3, Decimal("240")),
    ]

    position = calculate_position(fills, Decimal("230"))

    assert position.net_quantity == -5
    assert position.quantity == 5
    assert position.average_price == Decimal("250.000000")
    assert position.realized_pnl == Decimal("30.000000")
    assert position.unrealized_pnl == Decimal("100.000000")


def test_position_ledger_reversal_resets_average_to_new_side():
    fills = [
        Fill("US_EQ_NVDA", 4, "BUY", 5, Decimal("100")),
        Fill("US_EQ_NVDA", 4, "SELL", 8, Decimal("105")),
    ]

    position = calculate_position(fills, Decimal("101"))

    assert position.net_quantity == -3
    assert position.average_price == Decimal("105.000000")
    assert position.realized_pnl == Decimal("25.000000")
    assert position.unrealized_pnl == Decimal("12.000000")

