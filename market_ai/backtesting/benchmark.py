"""Backtesting engine benchmark harness.

Provides ``BacktestBenchmark``, which runs every *available* engine in a
``BacktestEngineRegistry`` against the same OHLCV dataset and entry/exit
signals, recording wall-clock elapsed time alongside the standardised
``BacktestResult``.

Typical usage
-------------
>>> import pandas as pd
>>> from market_ai.backtesting.benchmark import BacktestBenchmark
>>> from market_ai.backtesting.adapters.registry import get_default_registry
>>>
>>> benchmark = BacktestBenchmark(get_default_registry())
>>> results = benchmark.run(ohlcv_df, entries, exits, init_cash=10_000)
>>> df = benchmark.to_dataframe(results)
>>> print(df.to_string())
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import List, Optional

import pandas as pd

from market_ai.backtesting.adapters.base import BacktestResult
from market_ai.backtesting.adapters.registry import (
    BacktestEngineRegistry,
    get_default_registry,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BenchmarkResult:
    """Single-engine benchmark outcome."""

    engine: str
    elapsed_seconds: float
    backtest_result: BacktestResult
    error: Optional[str] = None


class BacktestBenchmark:
    """Runs all available backtesting engines and collects timing + results.

    Parameters
    ----------
    registry:
        ``BacktestEngineRegistry`` to source adapters from.  Defaults to the
        module-level singleton (``get_default_registry()``).
    """

    def __init__(self, registry: Optional[BacktestEngineRegistry] = None) -> None:
        self._registry = registry or get_default_registry()

    # ── Public API ────────────────────────────────────────────────────────────

    def run(
        self,
        ohlcv: pd.DataFrame,
        entries: pd.Series,
        exits: pd.Series,
        init_cash: float = 10_000.0,
    ) -> List[BenchmarkResult]:
        """Run every available engine and return a list of ``BenchmarkResult``.

        Engines that are not installed are skipped (logged at DEBUG).
        Engines that raise during ``run()`` are captured as error entries so
        the benchmark continues with remaining engines.
        """
        results: List[BenchmarkResult] = []
        report = self._registry.availability_report()

        for availability in report:
            if not availability.available:
                logger.debug(
                    "Skipping '%s': %s", availability.name, availability.reason
                )
                continue

            adapter = self._registry.resolve(availability.name)
            logger.info("Benchmarking engine '%s'", availability.name)
            t0 = time.perf_counter()
            try:
                bt_result = adapter.run(ohlcv, entries, exits, init_cash=init_cash)
                elapsed = time.perf_counter() - t0
                results.append(
                    BenchmarkResult(
                        engine=availability.name,
                        elapsed_seconds=elapsed,
                        backtest_result=bt_result,
                    )
                )
                logger.info(
                    "  %s: elapsed=%.3fs return=%.2f%% trades=%d",
                    availability.name,
                    elapsed,
                    bt_result.total_return * 100,
                    bt_result.n_trades,
                )
            except Exception as exc:  # pragma: no cover
                elapsed = time.perf_counter() - t0
                logger.warning("Engine '%s' raised: %s", availability.name, exc)
                results.append(
                    BenchmarkResult(
                        engine=availability.name,
                        elapsed_seconds=elapsed,
                        backtest_result=BacktestResult(
                            engine=availability.name,
                            total_return=float("nan"),
                            max_drawdown=float("nan"),
                            n_trades=0,
                            win_rate=float("nan"),
                        ),
                        error=str(exc),
                    )
                )

        return results

    # ── Reporting helpers ─────────────────────────────────────────────────────

    @staticmethod
    def to_dataframe(results: List[BenchmarkResult]) -> pd.DataFrame:
        """Convert benchmark results to a tidy ``DataFrame`` for display."""
        rows = []
        for r in results:
            br = r.backtest_result
            rows.append(
                {
                    "engine": r.engine,
                    "elapsed_s": round(r.elapsed_seconds, 4),
                    "total_return_%": round(br.total_return * 100, 4),
                    "max_drawdown_%": round(br.max_drawdown * 100, 4),
                    "n_trades": br.n_trades,
                    "win_rate_%": round(br.win_rate * 100, 2),
                    "sharpe": br.sharpe_ratio,
                    "final_equity": br.final_equity,
                    "error": r.error,
                }
            )
        return pd.DataFrame(rows)
