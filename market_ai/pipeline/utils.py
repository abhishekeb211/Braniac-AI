from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def is_fresh(value: datetime | None, freshness_minutes: int, *, now: datetime | None = None) -> bool:
    value = ensure_utc(value)
    if value is None:
        return False
    now = ensure_utc(now) or utc_now()
    return now - value <= timedelta(minutes=freshness_minutes)


def as_signal_as_of(value: datetime | None) -> datetime:
    value = ensure_utc(value) or utc_now()
    return value.replace(second=0, microsecond=0)


def _json_default(value: Any) -> Any:
    if isinstance(value, datetime):
        return ensure_utc(value).isoformat() if value else None
    if isinstance(value, Decimal):
        return float(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def build_input_hash(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=_json_default)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
