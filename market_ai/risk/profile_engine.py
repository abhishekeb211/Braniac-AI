"""LOW_RISK profile engine for paper-trading and automation safety."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from market_ai.signals.contract import (
    ActionClass,
    SignalValue,
    is_executable_signal,
    normalize_action_class,
    normalize_signal,
)


LOW_RISK = "LOW_RISK"


@dataclass(frozen=True)
class RiskProfileLimits:
    name: str = LOW_RISK
    max_planned_loss_points: float = 50.0
    daily_loss_limit_points: float = -200.0
    max_open_trades: int = 3
    max_daily_orders: int = 5
    min_rrr: float = 1.5


@dataclass
class RiskProfileDecision:
    allowed: bool
    reason: str
    profile: str = LOW_RISK
    planned_loss_points: Optional[float] = None
    rrr: Optional[float] = None
    violations: list[str] = field(default_factory=list)


class LowRiskProfileEngine:
    """Applies the single supported LOW_RISK profile."""

    def __init__(self, limits: RiskProfileLimits | None = None) -> None:
        self.limits = limits or RiskProfileLimits()

    def evaluate_signal(
        self,
        *,
        signal: Any,
        action_class: Any,
        entry_price: Optional[float],
        stop_loss: Optional[float],
        target_1: Optional[float],
        open_trades_count: int = 0,
        daily_orders_count: int = 0,
        daily_points_pnl: float = 0.0,
    ) -> RiskProfileDecision:
        """Validate whether a signal can create a LOW_RISK paper trade."""
        violations: list[str] = []
        sig = normalize_signal(signal)
        action = normalize_action_class(action_class)

        if not is_executable_signal(sig, action):
            violations.append("signal_not_pass_executable")

        if open_trades_count >= self.limits.max_open_trades:
            violations.append("max_open_trades")

        if daily_orders_count >= self.limits.max_daily_orders:
            violations.append("max_daily_orders")

        if daily_points_pnl <= self.limits.daily_loss_limit_points:
            violations.append("daily_loss_limit")

        planned_loss = self.planned_loss_points(entry_price, stop_loss)
        if planned_loss is None:
            violations.append("missing_entry_or_stop_loss")
        elif planned_loss > self.limits.max_planned_loss_points:
            violations.append("planned_loss_too_large")

        rrr = self.risk_reward_ratio(entry_price, stop_loss, target_1)
        if rrr is None:
            violations.append("missing_target_or_invalid_risk")
        elif rrr < self.limits.min_rrr:
            violations.append("rrr_below_minimum")

        if violations:
            return RiskProfileDecision(
                allowed=False,
                reason="LOW_RISK blocked: " + ", ".join(violations),
                planned_loss_points=planned_loss,
                rrr=rrr,
                violations=violations,
            )

        return RiskProfileDecision(
            allowed=True,
            reason="LOW_RISK approved",
            planned_loss_points=planned_loss,
            rrr=rrr,
        )

    def enforce_bot_safety_settings(self, safety: dict[str, Any] | None) -> dict[str, Any]:
        """Clamp bot safety settings to LOW_RISK maximums."""
        raw = dict(safety or {})
        raw["daily_order_limit"] = min(
            int(raw.get("daily_order_limit", self.limits.max_daily_orders)),
            self.limits.max_daily_orders,
        )
        raw["max_loss_limit"] = min(
            float(raw.get("max_loss_limit", abs(self.limits.daily_loss_limit_points))),
            abs(self.limits.daily_loss_limit_points),
        )
        raw.setdefault("risk_profile", LOW_RISK)
        return raw

    @staticmethod
    def planned_loss_points(
        entry_price: Optional[float],
        stop_loss: Optional[float],
    ) -> Optional[float]:
        if entry_price is None or stop_loss is None:
            return None
        return abs(float(entry_price) - float(stop_loss))

    @staticmethod
    def risk_reward_ratio(
        entry_price: Optional[float],
        stop_loss: Optional[float],
        target_1: Optional[float],
    ) -> Optional[float]:
        if entry_price is None or stop_loss is None or target_1 is None:
            return None
        risk = abs(float(entry_price) - float(stop_loss))
        if risk <= 0:
            return None
        reward = abs(float(target_1) - float(entry_price))
        return reward / risk


def get_low_risk_engine() -> LowRiskProfileEngine:
    return LowRiskProfileEngine()

