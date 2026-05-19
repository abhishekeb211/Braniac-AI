from datetime import datetime, timezone
from zoneinfo import ZoneInfo

def normalize_to_utc(dt: datetime) -> datetime:
    """Normalize any datetime object (naive or aware) into standard UTC representation."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        # If naive, assume it's UTC and make it timezone-aware
        return dt.replace(tzinfo=timezone.utc)
    # If already aware, convert to UTC
    return dt.astimezone(timezone.utc)

def convert_utc_to_local(utc_dt: datetime, exchange: str) -> datetime:
    """
    Convert a UTC-aware datetime into a target exchange-local timezone.
    Supported exchanges:
      - nyse / nasdaq -> America/New_York
      - nse / bse -> Asia/Kolkata
      - crypto / utc -> UTC
    """
    if utc_dt is None:
        return None
        
    # Standardize input datetime to UTC-aware if naive
    if utc_dt.tzinfo is None:
        utc_dt = utc_dt.replace(tzinfo=timezone.utc)
    else:
        utc_dt = utc_dt.astimezone(timezone.utc)
        
    # Resolve exchange-local timezone
    exch = exchange.lower()
    if "ny" in exch or "nas" in exch or "us" in exch:
        tz_str = "America/New_York"
    elif "ns" in exch or "bse" in exch or "india" in exch:
        tz_str = "Asia/Kolkata"
    else:
        tz_str = "UTC"
        
    return utc_dt.astimezone(ZoneInfo(tz_str))
