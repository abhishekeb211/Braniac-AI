import pytest
from datetime import datetime, date, timezone
from market_ai.data.assets.exchange_calendar import is_trading_day, get_next_trading_day

def test_is_trading_day_weekends():
    """Verify weekends are correctly detected as non-trading days for NYSE and NSE."""
    saturday = datetime(2025, 10, 25) # Saturday
    sunday = datetime(2025, 10, 26)   # Sunday
    
    assert is_trading_day("nse", saturday) is False
    assert is_trading_day("nyse", sunday) is False
    # Crypto operates 24/7
    assert is_trading_day("crypto", saturday) is True
    assert is_trading_day("crypto", sunday) is True

def test_is_trading_day_holidays():
    """Verify known exchange holidays are correctly flagged as non-trading days."""
    nse_holi = datetime(2025, 3, 14)  # Holi 2025
    nyse_christmas = datetime(2025, 12, 25) # Christmas 2025
    
    assert is_trading_day("nse", nse_holi) is False
    assert is_trading_day("nyse", nyse_christmas) is False
    # Crypto operates 24/7
    assert is_trading_day("crypto", nse_holi) is True
    assert is_trading_day("crypto", nyse_christmas) is True

def test_is_trading_day_normal_days():
    """Verify regular business weekdays are flagged as trading days."""
    weekday = datetime(2025, 10, 22) # Wednesday
    assert is_trading_day("nse", weekday) is True
    assert is_trading_day("nyse", weekday) is True

def test_get_next_trading_day_skips_weekends_and_holidays():
    """Verify get_next_trading_day skips weekends and holidays to find the next open day."""
    # 1. Friday before weekend
    friday = datetime(2025, 10, 24, 10, 0, 0)
    nxt = get_next_trading_day("nyse", friday)
    assert nxt.date() == date(2025, 10, 27) # Should be Monday
    assert nxt.hour == 10
    
    # 2. Christmas Eve 2025 (Wednesday) -> Christmas Day 2025 (Thursday, Holiday) -> Friday (2025-12-26, open)
    christmas_eve = datetime(2025, 12, 24, 15, 30, 0)
    nxt_christmas = get_next_trading_day("nyse", christmas_eve)
    assert nxt_christmas.date() == date(2025, 12, 26) # Skipped Thursday (Christmas Day holiday)
    assert nxt_christmas.hour == 15
    assert nxt_christmas.minute == 30
