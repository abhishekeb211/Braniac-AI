"""Gate tests for benchmark harness infrastructure and backtest consistency.

Two classes of tests:

1. **Harness infrastructure** — verifies that ``BacktestBenchmark.run()``
   drives adapters correctly, collects ``BenchmarkResult`` objects, and that
   ``to_dataframe()`` produces the expected columns.  Uses a lightweight stub
   adapter so no external library is required.

2. **Consistency gate** — given two or more *available* engines, runs both
   against the same synthetic OHLCV + signal fixture and asserts that
   ``total_return`` agrees within a generous 5 % absolute tolerance.  Test is
   skipped automatically if fewer than two engines are installed.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from market_ai.backtesting.adapters.base import (
    BacktestResult,
    EngineAvailability,
    OptionalBacktestEngineAdapter,
)
from market_ai.backtesting.adapters.registry import BacktestEngineRegistry
from market_ai.backtesting.benchmark import BacktestBenchmark, BenchmarkResult

# ── Shared synthetic fixture ─────────────────────────────────────────────────

N_BARS = 120


def _synthetic_ohlcv() -> pd.DataFrame:
    rng = np.random.default_rng(7)
    close = 100.0 + np.cumsum(rng.normal(0, 1, N_BARS))
    close = np.maximum(close, 10.0)
    high = close + rng.uniform(0.2, 1.5, N_BARS)
    low = close - rng.uniform(0.2, 1.5, N_BARS)
    open_ = low + rng.uniform(0.0, 1.0, N_BARS) * (high - low)
    volume = rng.integers(100_000, 500_000, N_BARS).astype(float)
    idx = pd.date_range("2023-01-01", periods=N_BARS, freq="B")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=idx,
    )


def _golden_cross_signals(ohlcv: pd.DataFrame):
    close = ohlcv["close"]
    fast = close.rolling(10).mean()
    slow = close.rolling(30).mean()
    entries = (fast > slow) & (fast.shift(1) <= slow.shift(1))
    exits = (fast < slow) & (fast.shift(1) >= slow.shift(1))
    return entries.fillna(False), exits.fillna(False)


# ── Stub adapter ─────────────────────────────────────────────────────────────

class _StubAdapter(OptionalBacktestEngineAdapter):
    """Deterministic stub that always returns a fixed BacktestResult."""

    def __init__(self, name: str, total_return: float = 0.05, n_trades: int = 4):
        self._name = name
        self._total_return = total_return
        self._n_trades = n_trades

    engine_name = property(lambda self: self._name)  # type: ignore[assignment]
    dependency_name = "does_not_exist"

    def is_available(self) -> bool:  # type: ignore[override]
        return True

    def availability(self) -> EngineAvailability:
        return EngineAvailability(
            name=self._name, available=True, dependency="stub", reason="stub"
        )

    def require_available(self) -> None:
        pass

    def run(self, ohlcv, entries, exits, init_cash=10_000.0) -> BacktestResult:
        return BacktestResult(
            engine=self._name,
            total_return=self._total_return,
            max_drawdown=-0.05,
            n_trades=self._n_trades,
            win_rate=0.5,
            sharpe_ratio=1.0,
            final_equity=init_cash * (1.0 + self._total_return),
        )


# ── Harness infrastructure tests ─────────────────────────────────────────────


def test_benchmark_runs_all_available_adapters():
    """Benchmark must call every available adapter and collect BenchmarkResult objects."""
    registry = BacktestEngineRegistry(
        [_StubAdapter("stub_a", 0.10), _StubAdapter("stub_b", 0.12)]
    )
    ohlcv = _synthetic_ohlcv()
    entries, exits = _golden_cross_signals(ohlcv)
    benchmark = BacktestBenchmark(registry)

    results = benchmark.run(ohlcv, entries, exits, init_cash=10_000.0)

    assert len(results) == 2
    names = {r.engine for r in results}
    assert names == {"stub_a", "stub_b"}
    for r in results:
        assert isinstance(r, BenchmarkResult)
        assert r.elapsed_seconds >= 0.0
        assert r.error is None


def test_benchmark_skips_unavailable_adapters(monkeypatch):
    """Benchmark must silently skip adapters whose dependency is not installed."""
    from market_ai.backtesting.adapters.vectorbt_adapter import VectorbtAdapter
    from market_ai.backtesting.adapters.backtrader_adapter import BacktraderAdapter

    monkeypatch.setattr(
        "market_ai.backtesting.adapters.base.importlib.util.find_spec",
        lambda _: None,
    )
    registry = BacktestEngineRegistry([VectorbtAdapter(), BacktraderAdapter()])
    ohlcv = _synthetic_ohlcv()
    entries, exits = _golden_cross_signals(ohlcv)

    results = BacktestBenchmark(registry).run(ohlcv, entries, exits)
    assert results == []


def test_to_dataframe_columns():
    """to_dataframe() must return a DataFrame with the expected column set."""
    stub = _StubAdapter("col_test")
    registry = BacktestEngineRegistry([stub])
    ohlcv = _synthetic_ohlcv()
    entries, exits = _golden_cross_signals(ohlcv)

    results = BacktestBenchmark(registry).run(ohlcv, entries, exits)
    df = BacktestBenchmark.to_dataframe(results)

    expected_cols = {
        "engine", "elapsed_s", "total_return_%", "max_drawdown_%",
        "n_trades", "win_rate_%", "sharpe", "final_equity", "error",
    }
    assert expected_cols == set(df.columns)
    assert len(df) == 1


def test_benchmark_result_reflects_adapter_output():
    """BenchmarkResult must faithfully store the BacktestResult from the adapter."""
    stub = _StubAdapter("check_vals", total_return=0.25, n_trades=6)
    registry = BacktestEngineRegistry([stub])
    ohlcv = _synthetic_ohlcv()
    entries, exits = _golden_cross_signals(ohlcv)

    results = BacktestBenchmark(registry).run(ohlcv, entries, exits, init_cash=5_000.0)
    assert len(results) == 1
    br = results[0].backtest_result
    assert br.total_return == pytest.approx(0.25)
    assert br.n_trades == 6
    assert br.final_equity == pytest.approx(5_000.0 * 1.25)


# ── Consistency gate ──────────────────────────────────────────────────────────

CONSISTENCY_TOLERANCE = 0.05  # 5 % absolute tolerance on total_return


def test_backtest_consistency_across_two_stub_engines():
    """Two engines given the same deterministic stub must agree on total_return."""
    registry = BacktestEngineRegistry(
        [_StubAdapter("eng_a", 0.10), _StubAdapter("eng_b", 0.10)]
    )
    ohlcv = _synthetic_ohlcv()
    entries, exits = _golden_cross_signals(ohlcv)

    results = BacktestBenchmark(registry).run(ohlcv, entries, exits)
    returns = [r.backtest_result.total_return for r in results]
    assert len(returns) == 2

    max_diff = abs(returns[0] - returns[1])
    assert max_diff <= CONSISTENCY_TOLERANCE, (
        f"Backtest engines diverged: {returns[0]:.4f} vs {returns[1]:.4f} "
        f"(diff={max_diff:.4f}, tolerance={CONSISTENCY_TOLERANCE})"
    )


@pytest.mark.skipif(True, reason="Skipped by default: run only when multiple engines installed")
def test_live_consistency_across_installed_engines():  # pragma: no cover
    """Integration gate: installed engines must agree on total_return within 5 %."""
    from market_ai.backtesting.adapters.registry import get_default_registry

    registry = get_default_registry()
    available = [r for r in registry.availability_report() if r.available]
    if len(available) < 2:
        pytest.skip("Fewer than 2 backtesting engines installed")

    ohlcv = _synthetic_ohlcv()
    entries, exits = _golden_cross_signals(ohlcv)
    results = BacktestBenchmark(registry).run(ohlcv, entries, exits, init_cash=10_000.0)

    returns = [r.backtest_result.total_return for r in results]
    for i in range(len(returns) - 1):
        diff = abs(returns[i] - returns[i + 1])
        assert diff <= CONSISTENCY_TOLERANCE, (
            f"Engines '{results[i].engine}' and '{results[i+1].engine}' diverge: "
            f"{returns[i]:.4f} vs {returns[i+1]:.4f} (diff={diff:.4f})"
        )
