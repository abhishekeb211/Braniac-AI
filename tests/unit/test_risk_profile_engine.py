from market_ai.risk.profile_engine import LOW_RISK, LowRiskProfileEngine


def test_low_risk_approves_pass_signal_inside_limits():
    decision = LowRiskProfileEngine().evaluate_signal(
        signal="BUY",
        action_class="PASS",
        entry_price=100.0,
        stop_loss=90.0,
        target_1=120.0,
    )
    assert decision.allowed is True
    assert decision.profile == LOW_RISK
    assert decision.planned_loss_points == 10.0
    assert decision.rrr == 2.0


def test_low_risk_blocks_non_pass_and_bad_trade_shape():
    decision = LowRiskProfileEngine().evaluate_signal(
        signal="BUY",
        action_class="WARN",
        entry_price=100.0,
        stop_loss=40.0,
        target_1=120.0,
        open_trades_count=3,
        daily_orders_count=5,
        daily_points_pnl=-250.0,
    )
    assert decision.allowed is False
    assert "signal_not_pass_executable" in decision.violations
    assert "planned_loss_too_large" in decision.violations
    assert "max_open_trades" in decision.violations
    assert "max_daily_orders" in decision.violations
    assert "daily_loss_limit" in decision.violations


def test_low_risk_clamps_bot_safety_settings():
    settings = LowRiskProfileEngine().enforce_bot_safety_settings(
        {"daily_order_limit": 99, "max_loss_limit": 9999.0}
    )
    assert settings["daily_order_limit"] == 5
    assert settings["max_loss_limit"] == 200.0
    assert settings["risk_profile"] == "LOW_RISK"

