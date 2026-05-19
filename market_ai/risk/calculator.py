from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

def calculate_risk_reward(entry: float, target: float, stop_loss: float) -> dict:
    """
    Calculates risk-reward ratio and related metrics.
    """
    if entry <= 0:
        raise ValueError("Entry price must be greater than zero")
        
    risk = abs(entry - stop_loss)
    reward = abs(target - entry)
    
    if risk == 0:
        rr_ratio = 0.0
    else:
        rr_ratio = reward / risk
        
    return {
        "risk": risk,
        "reward": reward,
        "rr_ratio": round(rr_ratio, 2),
        "target_pct": round((reward / entry) * 100, 2),
        "stop_loss_pct": round((risk / entry) * 100, 2)
    }

def calculate_position_size(capital: float, risk_pct: float, entry: float, stop_loss: float) -> dict:
    """
    Calculates quantity based on risk per trade.
    """
    if capital <= 0 or risk_pct <= 0 or entry <= 0:
        raise ValueError("Capital, risk percent, and entry price must be greater than zero")
        
    risk_amount = capital * (risk_pct / 100)
    risk_per_share = abs(entry - stop_loss)
    
    if risk_per_share == 0:
        quantity = 0.0
    else:
        quantity = risk_amount / risk_per_share
        
    return {
        "risk_amount": risk_amount,
        "risk_per_share": risk_per_share,
        "quantity": int(quantity),  # Assume integer quantity for simplicity
        "total_cost": int(quantity) * entry
    }
