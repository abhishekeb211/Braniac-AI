from market_ai.risk.calculator import calculate_risk_reward, calculate_position_size

def test_calculate_risk_reward():
    res = calculate_risk_reward(entry=100.0, target=120.0, stop_loss=90.0)
    assert res["risk"] == 10.0
    assert res["reward"] == 20.0
    assert res["rr_ratio"] == 2.0
    assert res["target_pct"] == 20.0
    assert res["stop_loss_pct"] == 10.0

def test_calculate_position_size():
    res = calculate_position_size(capital=10000.0, risk_pct=1.0, entry=100.0, stop_loss=90.0)
    assert res["risk_amount"] == 100.0
    assert res["risk_per_share"] == 10.0
    assert res["quantity"] == 10
    assert res["total_cost"] == 1000.0
