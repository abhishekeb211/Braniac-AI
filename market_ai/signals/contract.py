"""Canonical signal contract shared by APIs, bots, reports, and UI.

The database historically stored ``bullish`` / ``bearish`` / ``neutral`` /
``avoid`` in ``signals.signal``. New code should use the uppercase contract
defined here while still accepting legacy values at boundaries.
"""

from __future__ import annotations

from enum import Enum
from typing import Any


class SignalValue(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"
    AVOID = "AVOID"


class SignalDirection(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    NEUTRAL = "NEUTRAL"


class ActionClass(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    REJECT = "REJECT"


_SIGNAL_ALIASES = {
    "BUY": SignalValue.BUY,
    "BULLISH": SignalValue.BUY,
    "LONG": SignalValue.BUY,
    "SELL": SignalValue.SELL,
    "BEARISH": SignalValue.SELL,
    "SHORT": SignalValue.SELL,
    "HOLD": SignalValue.HOLD,
    "NEUTRAL": SignalValue.HOLD,
    "AVOID": SignalValue.AVOID,
    "REJECT": SignalValue.AVOID,
}


def normalize_signal(value: Any) -> str:
    """Return the canonical signal value for user/API/DB input."""
    if value is None:
        return SignalValue.HOLD.value
    key = str(value).strip().upper()
    return _SIGNAL_ALIASES.get(key, SignalValue.HOLD).value


def normalize_direction(value: Any) -> str:
    """Return BUY, SELL, or NEUTRAL."""
    signal = normalize_signal(value)
    if signal == SignalValue.BUY.value:
        return SignalDirection.BUY.value
    if signal == SignalValue.SELL.value:
        return SignalDirection.SELL.value
    key = str(value or "").strip().upper()
    if key in {SignalDirection.BUY.value, SignalDirection.SELL.value}:
        return key
    return SignalDirection.NEUTRAL.value


def normalize_action_class(value: Any) -> str:
    """Return PASS, WARN, or REJECT."""
    key = str(value or "").strip().upper()
    if key in {item.value for item in ActionClass}:
        return key
    return ActionClass.REJECT.value


def signal_from_direction(direction: Any, *, rejected: bool = False) -> str:
    """Map a directional signal to the canonical executable signal."""
    if rejected:
        return SignalValue.AVOID.value
    direction_value = normalize_direction(direction)
    if direction_value == SignalDirection.BUY.value:
        return SignalValue.BUY.value
    if direction_value == SignalDirection.SELL.value:
        return SignalValue.SELL.value
    return SignalValue.HOLD.value


def is_executable_signal(signal: Any, action_class: Any) -> bool:
    """True only for PASS BUY/SELL signals."""
    return (
        normalize_action_class(action_class) == ActionClass.PASS.value
        and normalize_signal(signal) in {SignalValue.BUY.value, SignalValue.SELL.value}
    )

