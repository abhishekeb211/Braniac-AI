import pytest
from unittest import mock
from pydantic import ValidationError
from config.settings import Settings, get_settings, validate_safety_gates

def test_settings_default_values():
    """Verify that default settings loads safely with real-money trading disabled."""
    settings = Settings()
    assert settings.enable_real_money_trading is False
    assert settings.enable_auto_order is False
    
    # Run the safety gate validate function
    validate_safety_gates(settings)  # Should not raise any exception

def test_block_real_money_trading_validator():
    """Verify real-money trading is parsed, then blocked by missing runtime guardrails."""
    settings = Settings(enable_real_money_trading=True)
    assert settings.enable_real_money_trading is True
    with pytest.raises(ValueError) as exc_info:
        validate_safety_gates(settings)
    assert "ENABLE_REAL_MONEY_TRADING requires live trading guardrails" in str(exc_info.value)

def test_block_auto_order_validator():
    """Verify auto-order is parsed, then blocked unless real-money trading is configured."""
    settings = Settings(enable_auto_order=True)
    assert settings.enable_auto_order is True
    with pytest.raises(ValueError) as exc_info:
        validate_safety_gates(settings)
    assert "ENABLE_AUTO_ORDER requires ENABLE_REAL_MONEY_TRADING=true" in str(exc_info.value)

def test_validate_safety_gates_raises_error():
    """Verify validate_safety_gates raises ValueError when violated."""
    # We mock properties directly or bypass validation for test purposes
    mock_settings = mock.Mock(spec=Settings)
    mock_settings.enable_real_money_trading = True
    mock_settings.enable_auto_order = False
    mock_settings.enable_live_trading = False
    mock_settings.live_trading_kill_switch = True
    mock_settings.live_trading_environment_confirmed = False
    mock_settings.live_broker_adapter = "none"
    
    with pytest.raises(ValueError) as exc_info:
        validate_safety_gates(mock_settings)
    assert "ENABLE_REAL_MONEY_TRADING requires live trading guardrails" in str(exc_info.value)
    
    mock_settings.enable_real_money_trading = False
    mock_settings.enable_auto_order = True
    
    with pytest.raises(ValueError) as exc_info:
        validate_safety_gates(mock_settings)
    assert "ENABLE_AUTO_ORDER requires ENABLE_REAL_MONEY_TRADING=true" in str(exc_info.value)

def test_validate_safety_gates_allows_guarded_live_ready_configuration():
    """Verify live-capable configuration can boot once all guardrails are explicit."""
    settings = Settings(
        enable_live_trading=True,
        enable_real_money_trading=True,
        live_trading_environment_confirmed=True,
        live_trading_kill_switch=False,
        live_broker_adapter="adapter_boundary",
    )
    validate_safety_gates(settings)

def test_get_settings_caching_and_gating():
    """Verify get_settings returns cached config and triggers safety gating."""
    # Clear cache before run
    get_settings.cache_clear()
    
    settings = get_settings()
    assert isinstance(settings, Settings)
    
    # Assert cache is active
    settings_secondary = get_settings()
    assert settings is settings_secondary
    
    # Clear cache to clean up
    get_settings.cache_clear()
