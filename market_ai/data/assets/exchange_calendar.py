"""
Exchange and market calendar utilities.

Three calendar types:
  - NYSE calendar for US equities / US indices
  - NSE/BSE calendar for Indian equities
  - 24/7 calendar for crypto (no sessions, no holidays)
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Literal

# Public holidays for NSE/BSE 2024-2025 (extend annually)
# Source: NSE official holiday list
_NSE_HOLIDAYS: frozenset[date] = frozenset(
    {
        # 2025
        date(2025, 1, 26),   # Republic Day
        date(2025, 3, 14),   # Holi
        date(2025, 4, 14),   # Dr. Ambedkar Jayanti / Good Friday overlapping
        date(2025, 4, 18),   # Good Friday
        date(2025, 5, 1),    # Maharashtra Day
        date(2025, 8, 15),   # Independence Day
        date(2025, 10, 2),   # Gandhi Jayanti
        date(2025, 10, 24),  # Dussehra
        date(2025, 11, 5),   # Diwali Laxmi Puja
        date(2025, 12, 25),  # Christmas
        # 2026 (provisional — update from NSE official list)
        date(2026, 1, 26),   # Republic Day
        date(2026, 3, 3),    # Holi
        date(2026, 4, 3),    # Good Friday
        date(2026, 5, 1),    # Maharashtra Day
        date(2026, 8, 15),   # Independence Day
        date(2026, 10, 2),   # Gandhi Jayanti
        date(2026, 12, 25),  # Christmas
    }
)

CalendarType = Literal["nyse", "nse", "crypto"]


def get_calendar_type(asset_type: str) -> CalendarType:
    """Map an asset_type string to the appropriate calendar."""
    if asset_type in ("equity_us", "index_us"):
        return "nyse"
    if asset_type in ("equity_india", "index_india"):
        return "nse"
    if asset_type == "crypto":
        return "crypto"
    # Default — treat unknown types as 24/7
    return "crypto"


def is_trading_day(dt_or_exchange: date | str, calendar_or_dt: CalendarType | datetime) -> bool:
    """
    Return True if dt is a valid trading day for the given calendar.
    Supports two signatures:
      1. is_trading_day(dt: date, calendar: CalendarType) -> bool (original)
      2. is_trading_day(exchange: str, dt: datetime) -> bool (Phase 6)
    """
    if isinstance(dt_or_exchange, str):
        # Signature 2: (exchange: str, dt: datetime)
        exchange = dt_or_exchange.lower()
        dt = calendar_or_dt
        if isinstance(dt, datetime):
            dt = dt.date()
        # Map exchange to calendar type
        calendar = "nyse" if "ny" in exchange or "nas" in exchange else ("nse" if "ns" in exchange or "bse" in exchange else "crypto")
    else:
        # Signature 1: (dt: date, calendar: CalendarType)
        dt = dt_or_exchange
        if isinstance(dt, datetime):
            dt = dt.date()
        calendar = calendar_or_dt

    if calendar == "crypto":
        return True
    if calendar in ("nyse", "nse"):
        if dt.weekday() >= 5:   # Saturday=5, Sunday=6
            return False
        if calendar == "nse":
            return dt not in _NSE_HOLIDAYS
        # NYSE: public holidays simplified
        _NYSE_HOLIDAYS: frozenset[date] = frozenset(
            {
                date(2025, 1, 1),   # New Year's Day
                date(2025, 1, 20),  # MLK Day
                date(2025, 2, 17),  # Presidents' Day
                date(2025, 4, 18),  # Good Friday
                date(2025, 5, 26),  # Memorial Day
                date(2025, 6, 19),  # Juneteenth
                date(2025, 7, 4),   # Independence Day
                date(2025, 9, 1),   # Labor Day
                date(2025, 11, 27), # Thanksgiving
                date(2025, 12, 25), # Christmas
                date(2026, 1, 1),
                date(2026, 1, 19),
                date(2026, 2, 16),
                date(2026, 4, 3),
                date(2026, 5, 25),
                date(2026, 6, 19),
                date(2026, 7, 3),   # observed
                date(2026, 9, 7),
                date(2026, 11, 26),
                date(2026, 12, 25),
            }
        )
        return dt not in _NYSE_HOLIDAYS
    return True


def last_trading_day(calendar: CalendarType, reference: date | None = None) -> date:
    """Return the most recent trading day on or before `reference` (default: today)."""
    candidate = reference or date.today()
    for _ in range(10):
        if is_trading_day(candidate, calendar):
            return candidate
        candidate = candidate - timedelta(days=1)
    raise RuntimeError(f"Could not find a recent trading day for calendar '{calendar}'")


def next_trading_day(calendar: CalendarType, reference: date | None = None) -> date:
    """Return the first trading day strictly after `reference` (default: today)."""
    candidate = (reference or date.today()) + timedelta(days=1)
    for _ in range(10):
        if is_trading_day(candidate, calendar):
            return candidate
        candidate = candidate + timedelta(days=1)
    raise RuntimeError(f"Could not find next trading day for calendar '{calendar}'")


def market_open_time(calendar: CalendarType) -> str:
    """Return the local market open time string (HH:MM)."""
    return {"nyse": "09:30", "nse": "09:15", "crypto": "00:00"}[calendar]


def market_close_time(calendar: CalendarType) -> str:
    """Return the local market close time string (HH:MM)."""
    return {"nyse": "16:00", "nse": "15:30", "crypto": "23:59"}[calendar]


def market_open_utc(calendar: CalendarType, reference: date | None = None) -> datetime:
    """Return today's market open as a UTC-aware datetime."""
    ref = reference or date.today()
    offsets = {"nyse": timedelta(hours=-5), "nse": timedelta(hours=5, minutes=30), "crypto": timedelta(0)}
    times = {"nyse": (9, 30), "nse": (9, 15), "crypto": (0, 0)}
    h, m = times[calendar]
    local_open = datetime(ref.year, ref.month, ref.day, h, m, tzinfo=timezone(offsets[calendar]))
    return local_open.astimezone(timezone.utc)


def market_close_utc(calendar: CalendarType, reference: date | None = None) -> datetime:
    """Return today's market close as a UTC-aware datetime."""
    ref = reference or date.today()
    offsets = {"nyse": timedelta(hours=-5), "nse": timedelta(hours=5, minutes=30), "crypto": timedelta(0)}
    times = {"nyse": (16, 0), "nse": (15, 30), "crypto": (23, 59)}
    h, m = times[calendar]
    local_close = datetime(ref.year, ref.month, ref.day, h, m, tzinfo=timezone(offsets[calendar]))
    return local_close.astimezone(timezone.utc)


def get_next_trading_day(exchange: str, start_dt: datetime) -> datetime:
    """
    Compute the first trading day strictly after start_dt (Phase 6).
    """
    cal = "nyse" if "ny" in exchange.lower() or "nas" in exchange.lower() else ("nse" if "ns" in exchange.lower() or "bse" in exchange.lower() else "crypto")
    ref_date = start_dt.date()
    nxt_date = next_trading_day(cal, ref_date)
    return datetime(nxt_date.year, nxt_date.month, nxt_date.day, start_dt.hour, start_dt.minute, start_dt.second, tzinfo=start_dt.tzinfo)

