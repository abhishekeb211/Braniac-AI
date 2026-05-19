from market_ai.signals.contract import (
    is_executable_signal,
    normalize_action_class,
    normalize_direction,
    normalize_signal,
    signal_from_direction,
)


def test_signal_contract_normalizes_legacy_values():
    assert normalize_signal("bullish") == "BUY"
    assert normalize_signal("bearish") == "SELL"
    assert normalize_signal("neutral") == "HOLD"
    assert normalize_signal("avoid") == "AVOID"
    assert normalize_direction("bullish") == "BUY"
    assert normalize_direction("unknown") == "NEUTRAL"
    assert normalize_action_class("pass") == "PASS"
    assert normalize_action_class("bad") == "REJECT"


def test_signal_contract_execution_rules():
    assert signal_from_direction("BUY") == "BUY"
    assert signal_from_direction("SELL") == "SELL"
    assert signal_from_direction("NEUTRAL") == "HOLD"
    assert signal_from_direction("BUY", rejected=True) == "AVOID"
    assert is_executable_signal("bullish", "PASS") is True
    assert is_executable_signal("BUY", "WARN") is False
    assert is_executable_signal("HOLD", "PASS") is False

