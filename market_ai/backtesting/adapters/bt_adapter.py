"""Backtesting engine adapter wrapping ``bt`` (optional).

``bt`` is a portfolio-level backtesting framework built on top of ``ffn``.
The adapter encodes the entry/exit signals as a ``bt.Strategy`` using a
``WeighTarget`` approach: 1.0 weight on entry, 0.0 weight on exit.
"""

from __future__ import annotations

import pandas as pd

from market_ai.backtesting.adapters.base import (
    BacktestResult,
    OptionalBacktestEngineAdapter,
)

_ASSET_NAME = "asset"


class BtAdapter(OptionalBacktestEngineAdapter):
    """Adapter for the ``bt`` portfolio backtesting library."""

    engine_name = "bt"
    dependency_name = "bt"

    def run(
        self,
        ohlcv: pd.DataFrame,
        entries: pd.Series,
        exits: pd.Series,
        init_cash: float = 10_000.0,
    ) -> BacktestResult:
        self.require_available()
        import bt  # type: ignore

        close = ohlcv["close"].copy()
        close.name = _ASSET_NAME
        price_df = close.to_frame()

        # Build a target-weight series: 1.0 when long, 0.0 when flat
        entry_flags = entries.reindex(ohlcv.index, fill_value=False)
        exit_flags = exits.reindex(ohlcv.index, fill_value=False)

        weight = pd.Series(0.0, index=ohlcv.index, name=_ASSET_NAME)
        in_position = False
        for ts in ohlcv.index:
            if entry_flags.get(ts, False):
                in_position = True
            if exit_flags.get(ts, False):
                in_position = False
            weight.loc[ts] = 1.0 if in_position else 0.0

        target_weights = weight.to_frame()

        strategy = bt.Strategy(
            "signal_strategy",
            [
                bt.algos.WeighTarget(target_weights),
                bt.algos.Rebalance(),
            ],
        )

        backtest = bt.Backtest(strategy, price_df, initial_capital=init_cash)
        result = bt.run(backtest)

        stats = result.stats
        col = stats.columns[0]

        total_return = float(stats.loc["total_return", col])
        max_dd = float(stats.loc["max_drawdown", col])  # already negative fraction
        sharpe_val = stats.loc.get(("daily_sharpe", col), None) if "daily_sharpe" in stats.index else None

        # bt does not count discrete "trades" directly; approximate from weight changes
        weight_shifted = weight.shift(1).fillna(0.0)
        n_trades = int(((weight != weight_shifted)).sum())
        n_trades = max(n_trades // 2, 0)  # entry + exit pairs

        return BacktestResult(
            engine=self.engine_name,
            total_return=total_return,
            max_drawdown=max_dd,
            n_trades=n_trades,
            win_rate=0.0,  # bt does not expose per-trade P&L natively
            sharpe_ratio=float(sharpe_val) if sharpe_val is not None else None,
            final_equity=float(init_cash * (1.0 + total_return)),
        )
