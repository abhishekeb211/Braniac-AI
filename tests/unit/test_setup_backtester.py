"""
Unit tests for SetupBacktester.
"""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock

from market_ai.db.models import TradingSetup, OhlcvBar, BacktestRun
from market_ai.backtesting.setup_tester import SetupBacktester

@pytest.mark.asyncio
async def test_setup_backtester_metrics():
    db_session = MagicMock()
    db_session.execute = AsyncMock()
    db_session.commit = AsyncMock()
    db_session.add = MagicMock()
    db_session.add_all = MagicMock()
    
    backtester = SetupBacktester(db_session, slippage_pct=0.001, brokerage_pct=0.0005)
    
    now = datetime.now(timezone.utc)
    from_date = now - timedelta(days=30)
    to_date = now
    
    # Mock 4 setups
    setups = [
        TradingSetup(id=1, asset_id=1, entry_price=100.0, stop_loss=90.0, target_1=120.0, created_at=from_date),
        TradingSetup(id=2, asset_id=1, entry_price=100.0, stop_loss=90.0, target_1=120.0, created_at=from_date + timedelta(days=1)),
        TradingSetup(id=3, asset_id=1, entry_price=100.0, stop_loss=90.0, target_1=120.0, created_at=from_date + timedelta(days=2)),
        TradingSetup(id=4, asset_id=1, entry_price=100.0, stop_loss=90.0, target_1=120.0, created_at=from_date + timedelta(days=3)),
    ]
    
    # Mock OhlcvBars for each setup
    # Setup 1: Hits target (Win)
    bars1 = [OhlcvBar(high=125.0, low=95.0, close=122.0)]
    # Setup 2: Hits stop loss (Loss)
    bars2 = [OhlcvBar(high=110.0, low=85.0, close=88.0)]
    # Setup 3: Hits target (Win)
    bars3 = [OhlcvBar(high=130.0, low=95.0, close=125.0)]
    # Setup 4: Hits target (Win)
    bars4 = [OhlcvBar(high=121.0, low=95.0, close=120.0)]
    
    # We will mock db_session.execute to return these in order
    def execute_side_effect(*args, **kwargs):
        mock_res = MagicMock()
        # Look at the query text or just pop from a list
        stmt_str = str(args[0])
        if "trading_setups" in stmt_str:
            mock_res.scalars.return_value.all.return_value = setups
        elif "ohlcv_bars" in stmt_str:
            # Return the bars sequentially
            if not hasattr(execute_side_effect, "bar_index"):
                execute_side_effect.bar_index = 0
            
            bars_list = [bars1, bars2, bars3, bars4]
            idx = execute_side_effect.bar_index
            if idx < len(bars_list):
                mock_res.scalars.return_value.all.return_value = bars_list[idx]
                execute_side_effect.bar_index += 1
            else:
                mock_res.scalars.return_value.all.return_value = []
        return mock_res

    db_session.execute.side_effect = execute_side_effect
    
    run = await backtester.run_backtest(1, "anish_style_double_bottom", from_date, to_date)
    
    assert run is not None
    assert run.metrics["total_trades"] == 4
    assert run.metrics["win_rate"] == 0.75
    assert run.metrics["loss_rate"] == 0.25
    
    # 3 Wins, 1 Loss. 
    # Win calculation: 
    # actual_entry = 100 * 1.001 = 100.1
    # exit_price = 120 * (1 - 0.001) = 119.88
    # pnl = 119.88 - 100.1 = 19.78
    # brokerage = (100.1 + 119.88) * 0.0005 = 219.98 * 0.0005 = 0.10999
    # net_pnl = 19.78 - 0.10999 = 19.67001
    
    # Loss calculation:
    # exit_price = 90 * (1 - 0.001) = 89.91
    # pnl = 89.91 - 100.1 = -10.19
    # brokerage = (100.1 + 89.91) * 0.0005 = 190.01 * 0.0005 = 0.095005
    # net_pnl = -10.19 - 0.095005 = -10.285005
    
    assert run.metrics["profit_factor"] > 1.0
    assert run.metrics["expectancy"] > 0
