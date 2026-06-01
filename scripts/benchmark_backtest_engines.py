"""Benchmark all available backtesting engines on a synthetic OHLCV dataset.

Usage
-----
    python scripts/benchmark_backtest_engines.py [--bars 200] [--cash 10000] [--engine ENGINE]

This script generates a deterministic synthetic OHLCV price series, derives
a simple golden-cross entry/exit signal, then runs every installed backtesting
engine through ``BacktestBenchmark`` and prints a comparison table.

No live database connection is required.
"""

from __future__ import annotations

import argparse
import logging
import sys

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
logger = logging.getLogger("benchmark_engines")


# ── Synthetic data helpers ────────────────────────────────────────────────────


def _make_synthetic_ohlcv(n_bars: int = 200, seed: int = 42) -> pd.DataFrame:
    """Return a deterministic OHLCV DataFrame with a ``DatetimeIndex``."""
    rng = np.random.default_rng(seed)
    close = 100.0 + np.cumsum(rng.normal(0, 1, n_bars))
    close = np.maximum(close, 10.0)

    high = close + rng.uniform(0.2, 1.5, n_bars)
    low = close - rng.uniform(0.2, 1.5, n_bars)
    open_ = low + rng.uniform(0.0, 1.0, n_bars) * (high - low)
    volume = rng.integers(100_000, 1_000_000, n_bars).astype(float)

    idx = pd.date_range("2023-01-01", periods=n_bars, freq="B")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=idx,
    )


def _golden_cross_signals(ohlcv: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Return (entries, exits) boolean Series from a 10/30 SMA golden-cross."""
    close = ohlcv["close"]
    fast = close.rolling(10).mean()
    slow = close.rolling(30).mean()
    entries = (fast > slow) & (fast.shift(1) <= slow.shift(1))
    exits = (fast < slow) & (fast.shift(1) >= slow.shift(1))
    return entries.fillna(False), exits.fillna(False)


# ── Main ──────────────────────────────────────────────────────────────────────


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Benchmark installed backtesting engines on synthetic OHLCV data."
    )
    parser.add_argument("--bars", type=int, default=200, help="Number of OHLCV bars (default: 200)")
    parser.add_argument("--cash", type=float, default=10_000.0, help="Initial cash (default: 10000)")
    parser.add_argument("--engine", type=str, default=None, help="Run a single named engine only")
    args = parser.parse_args()

    from market_ai.backtesting.adapters.registry import get_default_registry
    from market_ai.backtesting.benchmark import BacktestBenchmark

    registry = get_default_registry()
    available = [r for r in registry.availability_report() if r.available]

    if not available:
        logger.error(
            "No backtesting engine is installed. Install one of: "
            "vectorbt, backtrader, backtesting, bt."
        )
        return 1

    logger.info("Available engines: %s", [r.name for r in available])

    ohlcv = _make_synthetic_ohlcv(n_bars=args.bars)
    entries, exits = _golden_cross_signals(ohlcv)
    n_signals = int(entries.sum())
    logger.info(
        "Synthetic OHLCV: %d bars, %d entry signals", len(ohlcv), n_signals
    )

    if args.engine:
        from market_ai.backtesting.adapters.registry import BacktestEngineRegistry
        named = registry.resolve(args.engine)
        from market_ai.backtesting.adapters.registry import BacktestEngineRegistry  # noqa: F811
        single_registry = BacktestEngineRegistry([named])  # type: ignore
        benchmark = BacktestBenchmark(single_registry)
    else:
        benchmark = BacktestBenchmark(registry)

    results = benchmark.run(ohlcv, entries, exits, init_cash=args.cash)

    if not results:
        logger.error("No benchmark results produced.")
        return 1

    df = BacktestBenchmark.to_dataframe(results)
    print("\n=== Backtesting Engine Benchmark ===")
    print(df.to_string(index=False))
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
