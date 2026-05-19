"""Option-chain analytics for persisted derivative snapshots."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class OptionQuote:
    strike_price: Decimal
    option_type: str
    last_price: Decimal | None = None
    bid: Decimal | None = None
    ask: Decimal | None = None
    volume: Decimal | None = None
    open_interest: Decimal | None = None
    change_in_oi: Decimal | None = None
    implied_volatility: float | None = None
    delta: float | None = None
    gamma: float | None = None
    theta: float | None = None
    vega: float | None = None
    rho: float | None = None
    expiry: date | None = None


def classify_moneyness(quote: OptionQuote, underlying_price: Decimal) -> str:
    if quote.strike_price == underlying_price:
        return "ATM"
    if quote.option_type == "call":
        return "ITM" if quote.strike_price < underlying_price else "OTM"
    return "ITM" if quote.strike_price > underlying_price else "OTM"


def calculate_pcr(quotes: list[OptionQuote]) -> float:
    call_oi = sum(float(q.open_interest or 0) for q in quotes if q.option_type == "call")
    put_oi = sum(float(q.open_interest or 0) for q in quotes if q.option_type == "put")
    return round(put_oi / call_oi, 6) if call_oi else 0.0


def calculate_max_pain(quotes: list[OptionQuote]) -> Decimal | None:
    strikes = sorted({q.strike_price for q in quotes})
    if not strikes:
        return None
    pain_by_strike: dict[Decimal, Decimal] = {}
    for settlement in strikes:
        total = Decimal("0")
        for q in quotes:
            oi = Decimal(q.open_interest or 0)
            if q.option_type == "call":
                total += max(Decimal("0"), settlement - q.strike_price) * oi
            else:
                total += max(Decimal("0"), q.strike_price - settlement) * oi
        pain_by_strike[settlement] = total
    return min(pain_by_strike, key=pain_by_strike.get)


def oi_buildup_label(quote: OptionQuote) -> str:
    change = Decimal(quote.change_in_oi or 0)
    if change > 0 and quote.option_type == "call":
        return "call_writing_or_long_buildup"
    if change > 0 and quote.option_type == "put":
        return "put_writing_or_long_buildup"
    if change < 0:
        return "short_covering_or_unwinding"
    return "neutral"


def summarize_chain(quotes: list[OptionQuote], underlying_price: Decimal) -> dict:
    by_strike: dict[Decimal, list[OptionQuote]] = defaultdict(list)
    expiries = sorted({q.expiry.isoformat() for q in quotes if q.expiry is not None})
    for quote in quotes:
        by_strike[quote.strike_price].append(quote)

    strikes = sorted(by_strike)
    atm = min(strikes, key=lambda strike: abs(strike - underlying_price)) if strikes else None
    max_pain = calculate_max_pain(quotes)
    return {
        "underlying_price": float(underlying_price),
        "expiries": expiries,
        "strike_count": len(strikes),
        "atm_strike": float(atm) if atm is not None else None,
        "pcr": calculate_pcr(quotes),
        "max_pain": float(max_pain) if max_pain is not None else None,
    }

