import pytest
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from market_ai.data.assets.timezone_normalizer import normalize_to_utc, convert_utc_to_local

def test_normalize_to_utc_naive():
    """Verify that naive datetimes are assumed to be UTC and normalized correctly."""
    dt = datetime(2025, 6, 15, 10, 30, 0)
    norm = normalize_to_utc(dt)
    assert norm.tzinfo == timezone.utc
    assert norm.hour == 10
    assert norm.minute == 30

def test_normalize_to_utc_aware():
    """Verify that timezone-aware datetimes convert properly to UTC."""
    # India Standard Time (IST, UTC+5:30)
    ist_tz = ZoneInfo("Asia/Kolkata")
    dt = datetime(2025, 6, 15, 15, 30, 0, tzinfo=ist_tz)
    norm = normalize_to_utc(dt)
    
    assert norm.tzinfo == timezone.utc
    # 15:30 IST - 5.5 hours = 10:00 UTC
    assert norm.hour == 10
    assert norm.minute == 0

def test_dst_shifts_america_new_york():
    """Verify conversion and normalization rules under America/New_York DST boundaries."""
    # 1. Winter / Standard Time (EST is UTC-5)
    est_utc = datetime(2025, 2, 10, 17, 0, 0, tzinfo=timezone.utc)
    ny_local_est = convert_utc_to_local(est_utc, "nyse")
    
    assert ny_local_est.tzinfo.key == "America/New_York"
    # UTC 17:00 - 5 hours = 12:00 EST
    assert ny_local_est.hour == 12
    assert ny_local_est.utcoffset().total_seconds() == -18000 # -5 hours
    
    # 2. Summer / Daylight Saving Time (EDT is UTC-4)
    edt_utc = datetime(2025, 7, 10, 16, 0, 0, tzinfo=timezone.utc)
    ny_local_edt = convert_utc_to_local(edt_utc, "nasdaq")
    
    assert ny_local_edt.tzinfo.key == "America/New_York"
    # UTC 16:00 - 4 hours = 12:00 EDT
    assert ny_local_edt.hour == 12
    assert ny_local_edt.utcoffset().total_seconds() == -14400 # -4 hours

def test_convert_to_india_local():
    """Verify UTC converts to India Standard Time (IST) correctly (no DST)."""
    utc_dt = datetime(2025, 6, 15, 10, 0, 0, tzinfo=timezone.utc)
    india_local = convert_utc_to_local(utc_dt, "nse")
    
    assert india_local.tzinfo.key == "Asia/Kolkata"
    # UTC 10:00 + 5.5 hours = 15:30 IST
    assert india_local.hour == 15
    assert india_local.minute == 30
    assert india_local.utcoffset().total_seconds() == 19800 # +5.5 hours
