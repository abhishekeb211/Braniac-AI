"""Backtesting engine adapter wrapping ``backtrader`` (optional).

``backtrader`` is an event-driven backtesting framework.  The adapter builds a
minimal signal-replay strategy: on each bar it checks the ``entries``/``exits``
boolean series and submits market orders accordingly.

The adapter translates ``backtrader`` output into a standardised
``BacktestResult``.  Only one position at a time is supported (consistent with
the platform's single-contract setup model).
"""

from __future__ import annotations

import pandas as pd

from market_ai.backtesting.adapters.base import (
    BacktestResult,
    OptionalBacktestEngineAdapter,
)


class BacktraderAdapter(OptionalBacktestEngineAdapter):
    """Adapter for the ``backtrader`` event-driven backtesting framework."""

    engine_name = "backtrader"
    dependency_name = "backtrader"

    def run(
        self,
        ohlcv: pd.DataFrame,
        entries: pd.Series,
        exits: pd.Series,
        init_cash: float = 10_000.0,
    ) -> BacktestResult:
        self.require_available()
        import backtrader as bt  # type: ignore

        # ── Build signal-replay strategy ─────────────────────────────────────
        entry_flags = entries.reindex(ohlcv.index, fill_value=False)
        exit_flags = exits.reindex(ohlcv.index, fill_value=False)
        trade_log: list[dict] = []

        class SignalStrategy(bt.Strategy):
            def __init__(self_inner):
                pass

            def next(self_inner):
                bar_dt = self_inner.datas[0].datetime.date(0)
                idx = ohlcv.index.normalize()
                bar_idx = ohlcv.index[ohlcv.index.normalize() == pd.Timestamp(bar_dt).normalize()]
                if len(bar_idx) == 0:
                    return
                label = bar_idx[0]

                if entry_flags.get(label, False) and not self_inner.position:
                    self_inner.buy()
                elif exit_flags.get(label, False) and self_inner.position:
                    self_inner.sell()

            def notify_trade(self_inner, trade):
                if trade.isclosed:
                    trade_log.append({
                        "pnl": trade.pnl,
                        "pnlcomm": trade.pnlcomm,
                    })

        # ── Wire up cerebro ──────────────────────────────────────────────────
        cerebro = bt.Cerebro()
        cerebro.addstrategy(SignalStrategy)
        cerebro.broker.setcash(init_cash)

        df_bt = ohlcv[["open", "high", "low", "close", "volume"]].copy()
        df_bt.index = pd.to_datetime(df_bt.index)
        data_feed = bt.feeds.PandasData(dataname=df_bt)
        cerebro.adddata(data_feed)

        cerebro.run()

        # ── Aggregate results ────────────────────────────────────────────────
        final_value = cerebro.broker.getvalue()
        total_return = (final_value - init_cash) / init_cash

        pnls = [t["pnlcomm"] for t in trade_log]
        n_trades = len(pnls)
        wins = sum(1 for p in pnls if p > 0)
        win_rate = wins / n_trades if n_trades > 0 else 0.0

        # Max drawdown: approximate from equity curve (not available natively
        # without an analyser; add Analyzer for full accuracy)
        cerebro2 = bt.Cerebro()
        cerebro2.addstrategy(SignalStrategy)
        cerebro2.broker.setcash(init_cash)
        cerebro2.adddata(bt.feeds.PandasData(dataname=df_bt.copy()))
        cerebro2.addanalyzer(bt.analyzers.DrawDown, _name="drawdown")
        cerebro2.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe", riskfreerate=0.0)
        results = cerebro2.run()
        strat = results[0]
        dd = strat.analyzers.drawdown.get_analysis()
        max_dd_pct = dd.get("max", {}).get("drawdown", 0.0)
        max_dd = -(max_dd_pct / 100.0)
        sr_analysis = strat.analyzers.sharpe.get_analysis()
        sharpe = sr_analysis.get("sharperatio", None)

        return BacktestResult(
            engine=self.engine_name,
            total_return=total_return,
            max_drawdown=max_dd,
            n_trades=n_trades,
            win_rate=win_rate,
            sharpe_ratio=float(sharpe) if sharpe is not None else None,
            final_equity=final_value,
        )
