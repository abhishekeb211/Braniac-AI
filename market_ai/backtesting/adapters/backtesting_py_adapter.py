"""Backtesting engine adapter wrapping ``backtesting`` (Backtesting.py, optional).

``backtesting`` (PyPI: ``backtesting``) is a lightweight strategy-testing
library.  The adapter builds a minimal signal-replay strategy using the
entry/exit boolean series and extracts standardised ``BacktestResult`` fields
from the ``bt.run()`` stats dict.
"""

from __future__ import annotations

import pandas as pd

from market_ai.backtesting.adapters.base import (
    BacktestResult,
    OptionalBacktestEngineAdapter,
)


class BacktestingPyAdapter(OptionalBacktestEngineAdapter):
    """Adapter for the ``backtesting`` (Backtesting.py) library."""

    engine_name = "backtesting_py"
    dependency_name = "backtesting"

    def run(
        self,
        ohlcv: pd.DataFrame,
        entries: pd.Series,
        exits: pd.Series,
        init_cash: float = 10_000.0,
    ) -> BacktestResult:
        self.require_available()
        from backtesting import Backtest, Strategy  # type: ignore

        entry_flags = entries.reindex(ohlcv.index, fill_value=False)
        exit_flags = exits.reindex(ohlcv.index, fill_value=False)

        # backtesting.py requires title-cased OHLCV columns + DatetimeIndex
        df = ohlcv.copy()
        df.columns = [c.capitalize() for c in df.columns]
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)

        # Capture signals into the closure; backtesting.py does not support
        # external signal injection natively, so we pass via class variable.
        class _SignalStrategy(Strategy):
            _entries = entry_flags
            _exits = exit_flags

            def init(self):
                pass

            def next(self):
                bar_label = self.data.index[-1]
                if self._entries.get(bar_label, False) and not self.position:
                    self.buy()
                elif self._exits.get(bar_label, False) and self.position:
                    self.position.close()

        bt_runner = Backtest(
            df,
            _SignalStrategy,
            cash=init_cash,
            commission=0.0,
            exclusive_orders=True,
        )
        stats = bt_runner.run()

        total_return = float(stats.get("Return [%]", 0.0)) / 100.0
        max_dd = float(stats.get("Max. Drawdown [%]", 0.0)) / -100.0
        n_trades = int(stats.get("# Trades", 0))
        win_rate_pct = stats.get("Win Rate [%]", None)
        win_rate = float(win_rate_pct) / 100.0 if win_rate_pct is not None else 0.0
        sharpe = stats.get("Sharpe Ratio", None)
        final_equity = float(stats.get("Equity Final [$]", init_cash))

        return BacktestResult(
            engine=self.engine_name,
            total_return=total_return,
            max_drawdown=max_dd,
            n_trades=n_trades,
            win_rate=win_rate,
            sharpe_ratio=float(sharpe) if sharpe is not None else None,
            final_equity=final_equity,
        )
