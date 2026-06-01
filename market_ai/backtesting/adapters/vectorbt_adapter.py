"""Backtesting engine adapter wrapping ``vectorbt`` (optional).

``vectorbt`` is a high-performance vectorized backtesting library.  This adapter
translates the platform's boolean entry/exit signal series into a ``vectorbt``
portfolio simulation and extracts standardised ``BacktestResult`` fields.
"""

from __future__ import annotations

import pandas as pd

from market_ai.backtesting.adapters.base import (
    BacktestResult,
    OptionalBacktestEngineAdapter,
)


class VectorbtAdapter(OptionalBacktestEngineAdapter):
    """Adapter for the ``vectorbt`` vectorized backtesting library."""

    engine_name = "vectorbt"
    dependency_name = "vectorbt"

    def run(
        self,
        ohlcv: pd.DataFrame,
        entries: pd.Series,
        exits: pd.Series,
        init_cash: float = 10_000.0,
    ) -> BacktestResult:
        self.require_available()
        import vectorbt as vbt  # type: ignore

        close = ohlcv["close"]
        portfolio = vbt.Portfolio.from_signals(
            close,
            entries.reindex(close.index, fill_value=False),
            exits.reindex(close.index, fill_value=False),
            init_cash=init_cash,
            freq="1D",
        )

        stats = portfolio.stats()
        total_return = float(stats.get("Total Return [%]", 0.0)) / 100.0
        max_dd = float(stats.get("Max Drawdown [%]", 0.0)) / -100.0
        n_trades = int(stats.get("Total Trades", 0))
        win_rate_pct = stats.get("Win Rate [%]", None)
        win_rate = float(win_rate_pct) / 100.0 if win_rate_pct is not None else 0.0
        sharpe = stats.get("Sharpe Ratio", None)

        return BacktestResult(
            engine=self.engine_name,
            total_return=total_return,
            max_drawdown=max_dd,
            n_trades=n_trades,
            win_rate=win_rate,
            sharpe_ratio=float(sharpe) if sharpe is not None else None,
            final_equity=float(portfolio.final_value()),
        )
