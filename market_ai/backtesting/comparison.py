"""
Backtest result comparison utility.

Accepts multiple BacktestRun rows (queried by the caller) and produces a
side-by-side comparison matrix plus a ranked summary so callers can identify
the best-performing strategy.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


COMPARISON_METRICS = [
    "mean_accuracy",
    "mean_f1",
    "mean_sharpe",
    "mean_max_drawdown",
    "mean_win_rate",
]

# Higher is better for all metrics except drawdown (lower is better)
_HIGHER_IS_BETTER = {
    "mean_accuracy": True,
    "mean_f1": True,
    "mean_sharpe": True,
    "mean_max_drawdown": False,
    "mean_win_rate": True,
}


@dataclass
class RunSummary:
    run_id: int
    symbol: str
    template_name: str
    status: str
    metrics: dict[str, Any]
    rank: int = 0


@dataclass
class ComparisonResult:
    runs: list[RunSummary]
    best_run_id: int | None
    metric_rankings: dict[str, list[int]]  # metric → sorted list of run_ids (best first)
    comparison_table: list[dict[str, Any]]  # one row per metric, columns per run_id


def compare_runs(run_records: list[Any]) -> ComparisonResult:
    """
    Compare a list of BacktestRun ORM objects.

    Parameters
    ----------
    run_records:
        List of BacktestRun ORM rows with at least: id, symbol, template_name,
        status, metrics (JSONB dict or None).

    Returns
    -------
    ComparisonResult
    """
    summaries: list[RunSummary] = []
    for run in run_records:
        m = run.metrics or {}
        summaries.append(
            RunSummary(
                run_id=run.id,
                symbol=run.symbol,
                template_name=run.template_name,
                status=run.status,
                metrics=m,
            )
        )

    if not summaries:
        return ComparisonResult(
            runs=[],
            best_run_id=None,
            metric_rankings={},
            comparison_table=[],
        )

    # Build per-metric rankings
    metric_rankings: dict[str, list[int]] = {}
    for metric in COMPARISON_METRICS:
        higher_is_better = _HIGHER_IS_BETTER[metric]
        valid = [(s.run_id, s.metrics.get(metric)) for s in summaries if s.metrics.get(metric) is not None]
        if not valid:
            metric_rankings[metric] = [s.run_id for s in summaries]
            continue
        valid.sort(key=lambda x: x[1], reverse=higher_is_better)
        metric_rankings[metric] = [run_id for run_id, _ in valid]

    # Overall rank: sum of per-metric position (lower total position = better)
    position_totals: dict[int, int] = {s.run_id: 0 for s in summaries}
    for metric, ordered_ids in metric_rankings.items():
        for pos, run_id in enumerate(ordered_ids):
            position_totals[run_id] = position_totals.get(run_id, 0) + pos

    sorted_by_rank = sorted(position_totals.items(), key=lambda x: x[1])
    rank_map = {run_id: rank + 1 for rank, (run_id, _) in enumerate(sorted_by_rank)}
    for s in summaries:
        s.rank = rank_map.get(s.run_id, len(summaries))

    best_run_id = sorted_by_rank[0][0] if sorted_by_rank else None

    # Comparison table: one row per metric
    comparison_table: list[dict[str, Any]] = []
    for metric in COMPARISON_METRICS:
        row: dict[str, Any] = {"metric": metric}
        best_val = None
        best_id = metric_rankings.get(metric, [None])[0]
        for s in summaries:
            val = s.metrics.get(metric)
            row[f"run_{s.run_id}"] = round(val, 4) if val is not None else None
        row["best_run_id"] = best_id
        comparison_table.append(row)

    return ComparisonResult(
        runs=sorted(summaries, key=lambda s: s.rank),
        best_run_id=best_run_id,
        metric_rankings=metric_rankings,
        comparison_table=comparison_table,
    )
