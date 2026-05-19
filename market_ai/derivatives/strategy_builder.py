"""Options strategy payoff, Greek aggregation, and templates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class StrategyLeg:
    option_type: str
    side: str
    strike_price: Decimal
    expiry: date
    quantity: int
    premium: Decimal
    delta: float | None = None
    gamma: float | None = None
    theta: float | None = None
    vega: float | None = None
    rho: float | None = None


def leg_expiry_payoff(leg: StrategyLeg, underlying_price: Decimal) -> Decimal:
    intrinsic = (
        max(Decimal("0"), underlying_price - leg.strike_price)
        if leg.option_type == "call"
        else max(Decimal("0"), leg.strike_price - underlying_price)
    )
    signed = Decimal("1") if leg.side == "BUY" else Decimal("-1")
    return (intrinsic - leg.premium) * Decimal(leg.quantity) * signed


def aggregate_greeks(legs: list[StrategyLeg]) -> dict[str, float]:
    totals = {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0, "rho": 0.0}
    for leg in legs:
        sign = 1.0 if leg.side == "BUY" else -1.0
        qty = float(leg.quantity)
        for greek in totals:
            value = getattr(leg, greek)
            totals[greek] += (value or 0.0) * qty * sign
    return {key: round(value, 6) for key, value in totals.items()}


def strategy_payoff(legs: list[StrategyLeg], underlying_prices: list[Decimal]) -> dict:
    points = [{"underlying_price": float(price), "payoff": float(sum(leg_expiry_payoff(leg, price) for leg in legs))} for price in underlying_prices]
    payoffs = [Decimal(str(point["payoff"])) for point in points]
    max_profit = max(payoffs) if payoffs else Decimal("0")
    max_loss = min(payoffs) if payoffs else Decimal("0")
    breakevens: list[float] = []
    for prev, curr in zip(points, points[1:]):
        p0 = Decimal(str(prev["payoff"]))
        p1 = Decimal(str(curr["payoff"]))
        if p0 == 0:
            breakevens.append(prev["underlying_price"])
        elif (p0 < 0 < p1) or (p0 > 0 > p1):
            x0 = Decimal(str(prev["underlying_price"]))
            x1 = Decimal(str(curr["underlying_price"]))
            ratio = abs(p0) / (abs(p0) + abs(p1))
            breakevens.append(float(x0 + (x1 - x0) * ratio))
    return {
        "points": points,
        "max_profit": float(max_profit),
        "max_loss": float(max_loss),
        "breakevens": [round(value, 6) for value in breakevens],
        "profit_zone": [point["underlying_price"] for point in points if point["payoff"] > 0],
        "loss_zone": [point["underlying_price"] for point in points if point["payoff"] < 0],
        "greeks": aggregate_greeks(legs),
    }


def scenario_prices(reference_price: Decimal, width_pct: Decimal = Decimal("0.2"), steps: int = 9) -> list[Decimal]:
    if steps < 2:
        return [reference_price]
    low = reference_price * (Decimal("1") - width_pct)
    high = reference_price * (Decimal("1") + width_pct)
    step = (high - low) / Decimal(steps - 1)
    return [(low + step * Decimal(idx)).quantize(Decimal("0.000001")) for idx in range(steps)]


def template_legs(template_name: str, underlying_price: Decimal, expiry: date, quantity: int = 1) -> list[StrategyLeg]:
    atm = underlying_price.quantize(Decimal("1"))
    premium = max(underlying_price * Decimal("0.02"), Decimal("1"))
    spread = max(underlying_price * Decimal("0.05"), Decimal("1")).quantize(Decimal("1"))
    templates = {
        "long_call": [StrategyLeg("call", "BUY", atm, expiry, quantity, premium)],
        "long_put": [StrategyLeg("put", "BUY", atm, expiry, quantity, premium)],
        "bull_call_spread": [
            StrategyLeg("call", "BUY", atm, expiry, quantity, premium),
            StrategyLeg("call", "SELL", atm + spread, expiry, quantity, premium / Decimal("2")),
        ],
        "bear_put_spread": [
            StrategyLeg("put", "BUY", atm, expiry, quantity, premium),
            StrategyLeg("put", "SELL", atm - spread, expiry, quantity, premium / Decimal("2")),
        ],
        "short_straddle": [
            StrategyLeg("call", "SELL", atm, expiry, quantity, premium),
            StrategyLeg("put", "SELL", atm, expiry, quantity, premium),
        ],
        "short_strangle": [
            StrategyLeg("call", "SELL", atm + spread, expiry, quantity, premium / Decimal("2")),
            StrategyLeg("put", "SELL", atm - spread, expiry, quantity, premium / Decimal("2")),
        ],
        "iron_condor": [
            StrategyLeg("put", "BUY", atm - spread * 2, expiry, quantity, premium / Decimal("4")),
            StrategyLeg("put", "SELL", atm - spread, expiry, quantity, premium / Decimal("2")),
            StrategyLeg("call", "SELL", atm + spread, expiry, quantity, premium / Decimal("2")),
            StrategyLeg("call", "BUY", atm + spread * 2, expiry, quantity, premium / Decimal("4")),
        ],
    }
    if template_name not in templates:
        raise ValueError(f"Unsupported strategy template: {template_name}")
    return templates[template_name]

