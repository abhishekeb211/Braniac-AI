"""
Portfolio analytics — compute Sharpe, Sortino, max-drawdown, win-rate
and other statistics from a list of closed PaperTrade rows.

All calculations are done in pure Python / math to avoid a heavy
pandas dependency at the module level (the data is already fetched
by the SQLAlchemy session before this module is called).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Sequence


@dataclass
class AnalyticsResult:
    """Summary statistics for a set of closed paper trades."""

    trade_count: int = 0
    win_count: int = 0
    loss_count: int = 0
    win_rate: float = 0.0          # fraction 0–1
    avg_win_pnl: float = 0.0
    avg_loss_pnl: float = 0.0      # negative value
    profit_factor: float = 0.0     # gross_wins / abs(gross_losses); 0 when no losses
    total_pnl: float = 0.0
    max_drawdown: float = 0.0      # largest peak-to-trough drop in cumulative PnL
    sharpe_ratio: float | None = None   # annualised; None when stdev == 0
    sortino_ratio: float | None = None  # annualised using downside deviation
    days_covered: int = 0
    pnl_series: list[float] = field(default_factory=list, repr=False)


def compute_analytics(pnl_values: Sequence[float]) -> AnalyticsResult:
    """
    Compute analytics from a sequence of per-trade PnL values (points_pnl).

    Parameters
    ----------
    pnl_values:
        Ordered sequence of ``points_pnl`` for closed trades. Positive =
        profit, negative = loss.

    Returns
    -------
    AnalyticsResult
        All metrics; Sharpe/Sortino are ``None`` when there is no variance.
    """
    result = AnalyticsResult(pnl_series=list(pnl_values))
    n = len(pnl_values)
    if n == 0:
        return result

    result.trade_count = n
    wins = [p for p in pnl_values if p > 0]
    losses = [p for p in pnl_values if p < 0]

    result.win_count = len(wins)
    result.loss_count = len(losses)
    result.win_rate = result.win_count / n
    result.avg_win_pnl = sum(wins) / len(wins) if wins else 0.0
    result.avg_loss_pnl = sum(losses) / len(losses) if losses else 0.0
    result.total_pnl = sum(pnl_values)

    gross_wins = sum(wins)
    gross_losses = abs(sum(losses))
    result.profit_factor = gross_wins / gross_losses if gross_losses > 0 else 0.0

    # Max drawdown on cumulative PnL series
    cumulative = 0.0
    peak = 0.0
    max_dd = 0.0
    for p in pnl_values:
        cumulative += p
        if cumulative > peak:
            peak = cumulative
        dd = peak - cumulative
        if dd > max_dd:
            max_dd = dd
    result.max_drawdown = max_dd

    # Sharpe ratio (annualised assuming 252 trading days)
    mean_pnl = result.total_pnl / n
    variance = sum((p - mean_pnl) ** 2 for p in pnl_values) / n
    stdev = math.sqrt(variance)
    if stdev > 0:
        result.sharpe_ratio = round((mean_pnl / stdev) * math.sqrt(252), 4)

    # Sortino ratio — uses only downside deviation
    downside_sq = [min(p, 0.0) ** 2 for p in pnl_values]
    downside_dev = math.sqrt(sum(downside_sq) / n)
    if downside_dev > 0:
        result.sortino_ratio = round((mean_pnl / downside_dev) * math.sqrt(252), 4)

    return result
