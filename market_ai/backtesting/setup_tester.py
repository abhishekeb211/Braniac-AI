"""
Setup Backtesting Engine.
Simulates historical performance of TradingSetups, accounting for slippage and brokerage.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional, Dict, Any, List

from sqlalchemy import select, and_, asc
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import TradingSetup, OhlcvBar, BacktestRun

logger = logging.getLogger(__name__)

class SetupBacktester:
    """
    Backtests a set of validated TradingSetups against historical OHLCV data.
    """
    def __init__(self, db: AsyncSession, slippage_pct: float = 0.001, brokerage_pct: float = 0.0005):
        self.db = db
        self.slippage_pct = slippage_pct
        self.brokerage_pct = brokerage_pct

    async def run_backtest(
        self, 
        asset_id: int, 
        template_name: str, 
        from_date: datetime, 
        to_date: datetime,
        timeframe: str = "1d"
    ) -> Optional[BacktestRun]:
        """
        Runs the backtest simulation and returns the completed BacktestRun record.
        """
        logger.info(
            "[START] run_backtest | asset_id=%s, template_name=%s, from_date=%s, to_date=%s, timeframe=%s",
            asset_id, template_name, from_date, to_date, timeframe
        )
        try:
            # 1. Fetch setups
            setups_result = await self.db.execute(
                select(TradingSetup)
                .where(
                    TradingSetup.asset_id == asset_id,
                    TradingSetup.template_name == template_name,
                    TradingSetup.status == "validated",
                    TradingSetup.created_at >= from_date,
                    TradingSetup.created_at <= to_date
                )
                .order_by(asc(TradingSetup.created_at))
            )
            setups = setups_result.scalars().all()

            if not setups:
                logger.info(
                    "[MITIGATED] No validated setups found for %s on asset %s between %s and %s.",
                    template_name, asset_id, from_date, to_date
                )
                return None

            # Fetch Asset Type
            asset_result = await self.db.execute(
                select(Asset).where(Asset.id == asset_id)
            )
            asset = asset_result.scalar_one_or_none()
            asset_type = asset.asset_type if asset else "equity_us"

            trades_to_save: List[BacktestTrade] = []
            gross_profits: List[float] = []
            gross_losses: List[float] = []
            equity_curve: List[float] = [1.0] # 1.0 = 100%

            from market_ai.backtesting.costs import CostModel

            for setup in setups:
                # 2. Simulate holding
                if not setup.entry_price or not setup.stop_loss or not setup.target_1:
                    continue

                entry = float(setup.entry_price)
                sl = float(setup.stop_loss)
                target = float(setup.target_1)
                
                is_long = target > entry
                
                # Slippage on entry
                actual_entry = entry * (1 + self.slippage_pct) if is_long else entry * (1 - self.slippage_pct)

                # Fetch forward bars
                bars_result = await self.db.execute(
                    select(OhlcvBar)
                    .where(
                        OhlcvBar.asset_id == asset_id,
                        OhlcvBar.interval == timeframe,
                        OhlcvBar.time > setup.created_at
                    )
                    .order_by(asc(OhlcvBar.time))
                    .limit(100) # Max 100 periods holding
                )
                bars = bars_result.scalars().all()

                trade_result = None
                exit_price = 0.0
                exit_time = None
                exit_reason = "timeout"
                hit_target = False
                hit_stop = False

                for bar in bars:
                    h = float(bar.high) if bar.high else 0.0
                    l = float(bar.low) if bar.low else 0.0
                    c = float(bar.close) if bar.close else 0.0

                    if is_long:
                        if l <= sl:
                            exit_price = sl * (1 - self.slippage_pct)
                            trade_result = "loss"
                            exit_time = bar.time
                            exit_reason = "stop"
                            hit_stop = True
                            break
                        elif h >= target:
                            exit_price = target * (1 - self.slippage_pct)
                            trade_result = "win"
                            exit_time = bar.time
                            exit_reason = "target"
                            hit_target = True
                            break
                    else:
                        if h >= sl:
                            exit_price = sl * (1 + self.slippage_pct)
                            trade_result = "loss"
                            exit_time = bar.time
                            exit_reason = "stop"
                            hit_stop = True
                            break
                        elif l <= target:
                            exit_price = target * (1 + self.slippage_pct)
                            trade_result = "win"
                            exit_time = bar.time
                            exit_reason = "target"
                            hit_target = True
                            break
                            
                if not trade_result:
                    # Timeout, close at last available close
                    if bars:
                        exit_price = float(bars[-1].close) if bars[-1].close else entry
                        exit_time = bars[-1].time
                        exit_reason = "timeout"
                        if is_long:
                            trade_result = "win" if exit_price > actual_entry else "loss"
                        else:
                            trade_result = "win" if exit_price < actual_entry else "loss"
                    else:
                        continue # No forward data

                # Calculate Gross PnL
                if is_long:
                    pnl = exit_price - actual_entry
                else:
                    pnl = actual_entry - exit_price

                # Apply Realistic Costs
                if asset_type == "equity_india":
                    costs = CostModel.calculate_india_equity_delivery(actual_entry, exit_price)
                else:
                    costs = CostModel.calculate_us_equity(actual_entry, exit_price)
                    
                net_pnl = pnl - costs.total_cost

                if net_pnl > 0:
                    gross_profits.append(net_pnl)
                else:
                    gross_losses.append(abs(net_pnl))

                # Store trade for summary metrics and individual logging
                trades_to_save.append(BacktestTrade(
                    entry_time=setup.created_at,
                    exit_time=exit_time,
                    entry_price=actual_entry,
                    exit_price=exit_price,
                    direction="long" if is_long else "short",
                    gross_pnl=pnl,
                    net_pnl=net_pnl,
                    brokerage_cost=costs.brokerage_cost,
                    slippage_cost=costs.total_cost - costs.brokerage_cost, # Sum of taxes/charges
                    hit_target=hit_target,
                    hit_stop=hit_stop,
                    exit_reason=exit_reason,
                    signal_available_at=setup.created_at
                ))
                
                # Update Equity Curve (relative change)
                ret = net_pnl / actual_entry
                equity_curve.append(equity_curve[-1] * (1 + ret))

            # 3. Calculate Metrics
            total_trades = len(trades_to_save)
            if total_trades == 0:
                logger.info("[MITIGATED] run_backtest completed with zero valid simulated trades.")
                return None

            wins = len(gross_profits)
            losses = len(gross_losses)
            
            win_rate = wins / total_trades
            loss_rate = losses / total_trades
            
            total_gross_profit = sum(gross_profits)
            total_gross_loss = sum(gross_losses)
            
            profit_factor = total_gross_profit / total_gross_loss if total_gross_loss > 0 else float('inf')
            
            avg_win = total_gross_profit / wins if wins > 0 else 0
            avg_loss = total_gross_loss / losses if losses > 0 else 0
            
            expectancy = (avg_win * win_rate) - (avg_loss * loss_rate)
            
            # Calculate Max Drawdown %
            equity_arr = np.array(equity_curve)
            peaks = np.maximum.accumulate(equity_arr)
            drawdowns = (equity_arr - peaks) / (peaks + 1e-9)
            max_drawdown = float(np.min(drawdowns))
            
            # Calculate Sharpe Ratio (daily approximation)
            rets = np.diff(equity_arr) / (equity_arr[:-1] + 1e-9)
            sharpe = float(np.mean(rets) / (np.std(rets) + 1e-9) * np.sqrt(252)) if len(rets) > 1 else 0.0
            
            metrics = {
                "total_trades": total_trades,
                "win_rate": round(win_rate, 4),
                "loss_rate": round(loss_rate, 4),
                "profit_factor": round(profit_factor, 4) if profit_factor != float('inf') else 999.0,
                "expectancy": round(expectancy, 4),
                "max_drawdown_pct": round(max_drawdown * 100, 2),
                "sharpe_ratio": round(sharpe, 4),
                "avg_win": round(avg_win, 4),
                "avg_loss": round(avg_loss, 4)
            }
            
            # 4. Save to DB
            run = BacktestRun(
                template_name=template_name,
                symbol=f"ASSET_{asset_id}",
                timeframe=timeframe,
                from_date=from_date,
                to_date=to_date,
                status="completed",
                metrics=metrics,
                promote_eligible=(win_rate > 0.55 and profit_factor > 1.2),
                completed_at=datetime.now(timezone.utc)
            )
            # Link trades to run
            for t in trades_to_save:
                t.run = run
                
            self.db.add(run)
            self.db.add_all(trades_to_save)
            await self.db.commit()
            
            logger.info(
                "[SUCCESS] run_backtest completed for %s. Trades: %d, WR: %.2f, PF: %.2f, Sharpe: %.2f",
                template_name, total_trades, win_rate, profit_factor, sharpe
            )
            return run

        except Exception as exc:
            logger.error(
                "[CRITICAL FAILURE] run_backtest failed unexpectedly for asset_id=%s, template_name=%s. Details: %s",
                asset_id, template_name, str(exc), exc_info=True
            )
            await self.db.rollback()
            return None

from market_ai.db.models import BacktestTrade, Asset
import numpy as np
from datetime import timezone
