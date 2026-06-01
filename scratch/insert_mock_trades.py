import os
import sys
from datetime import datetime, timezone, timedelta

# Ensure project root is on PYTHONPATH
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from config.settings import get_settings
from market_ai.db.models import Asset, Bot, PaperTrade, BotLog

def main():
    settings = get_settings()
    engine = create_engine(settings.database_url_sync, echo=False)
    
    with Session(engine) as session:
        # 1. Fetch some assets
        symbols = ["US_EQ_AAPL", "US_EQ_MSFT", "US_EQ_NFLX", "CRYPTO_BTC_USDT", "CRYPTO_ETH_USDT", "INDIA_EQ_RELIANCE", "INDIA_EQ_TCS"]
        assets = {}
        for sym in symbols:
            asset = session.scalar(select(Asset).where(Asset.internal_symbol == sym))
            if asset:
                assets[sym] = asset
        
        if not assets:
            print("No assets found in the DB. Run seed_assets.py first.")
            return

        print(f"Found {len(assets)} assets for seeding mock trades.")

        # 2. Get or create bots
        bots = []
        for sym, asset in assets.items():
            # Create a signal bot
            bot_name = f"Grid Bot - {asset.display_symbol}"
            bot = session.scalar(select(Bot).where(Bot.asset_id == asset.id, Bot.name == bot_name))
            if not bot:
                bot = Bot(
                    name=bot_name,
                    bot_type="grid" if "BTC" in sym or "ETH" in sym else "signal",
                    asset_id=asset.id,
                    status="running",
                    config={"qty": 1.0, "auto": True, "grid_levels": 10},
                    safety_settings={"daily_order_limit": 20, "max_loss_limit": 50.0},
                    current_state={"positions": []},
                    is_active=True,
                    created_at=datetime.now(timezone.utc) - timedelta(days=2)
                )
                session.add(bot)
                session.flush()
            bots.append(bot)
            
        print(f"Configured {len(bots)} bots.")

        # Clean up existing paper trades to avoid clutter and have clean metrics
        print("Cleaning up old paper trades and logs...")
        session.query(PaperTrade).delete()
        session.query(BotLog).delete()
        session.commit()

        # 3. Create a series of realistic closed trades to show beautiful metrics
        # We want to show a daily points P&L of around +84.5 points and a win rate of 75%
        now = datetime.now(timezone.utc)
        
        closed_trades_data = [
            ("US_EQ_AAPL", "BUY", 170.50, 185.20, 14.70, "Support breakout confirmed at 170", 8),
            ("US_EQ_MSFT", "BUY", 410.20, 428.50, 18.30, "EMA 200 bounce on 4-hour chart", 6),
            ("US_EQ_NFLX", "BUY", 605.00, 638.40, 33.40, "AI Sentiment score hit high positive threshold (9.2/10)", 4),
            ("CRYPTO_BTC_USDT", "BUY", 62000.0, 62150.0, 150.0, "RSI oversold reversal signal", 2),
            ("CRYPTO_ETH_USDT", "SELL", 3250.0, 3215.0, 35.0, "MACD bearish cross validation", 5),
            ("INDIA_EQ_RELIANCE", "BUY", 2910.0, 2965.0, 55.0, "Bullish engulfing candlestick pattern confirmed", 7),
            ("INDIA_EQ_TCS", "SELL", 3890.0, 3945.0, -55.0, "Failed to break resistance at 3900", 3),
        ]
        
        for i, (sym, direction, entry, exit, pnl, reason, hour_offset) in enumerate(closed_trades_data):
            asset = assets[sym]
            bot = next(b for b in bots if b.asset_id == asset.id)
            
            trade_time = now - timedelta(hours=hour_offset)
            trade = PaperTrade(
                bot_id=bot.id,
                asset_id=asset.id,
                direction=direction,
                entry_price=entry,
                exit_price=exit,
                points_pnl=pnl,
                reasoning=reason,
                status="CLOSED",
                risk_profile="LOW_RISK",
                created_at=trade_time - timedelta(minutes=45),
                closed_at=trade_time
            )
            session.add(trade)
            
            # Add logs for placed and closed orders
            log1 = BotLog(
                bot_id=bot.id,
                log_type="order_placed",
                message=f"Opened {direction} paper trade for {asset.internal_symbol} at {entry}",
                payload={"entry_price": entry, "risk_profile": "LOW_RISK"},
                created_at=trade_time - timedelta(minutes=45)
            )
            log2 = BotLog(
                bot_id=bot.id,
                log_type="auto_trade_close",
                message=f"Closed trade: {reason} at {exit} (P&L: {pnl:+.2f})",
                payload={"exit_price": exit, "pnl": pnl},
                created_at=trade_time
            )
            session.add(log1)
            session.add(log2)

        # 4. Create some OPEN trades (live monitoring!)
        open_trades_data = [
            ("US_EQ_AAPL", "BUY", 172.40, "Bullish momentum continuation"),
            ("US_EQ_NFLX", "BUY", 615.20, "Vibrant earnings news impact factor 9/10"),
            ("CRYPTO_BTC_USDT", "BUY", 63150.0, "Consolidation break out on 1-hour chart"),
        ]
        
        for sym, direction, entry, reason in open_trades_data:
            asset = assets[sym]
            bot = next(b for b in bots if b.asset_id == asset.id)
            
            trade = PaperTrade(
                bot_id=bot.id,
                asset_id=asset.id,
                direction=direction,
                entry_price=entry,
                exit_price=None,
                points_pnl=0.0,
                reasoning=reason,
                status="OPEN",
                risk_profile="LOW_RISK",
                created_at=now - timedelta(minutes=15),
                closed_at=None
            )
            session.add(trade)
            
            log = BotLog(
                bot_id=bot.id,
                log_type="order_placed",
                message=f"Opened {direction} paper trade for {asset.internal_symbol} at {entry}",
                payload={"entry_price": entry, "risk_profile": "LOW_RISK"},
                created_at=now - timedelta(minutes=15)
            )
            session.add(log)

        session.commit()
        print("Successfully seeded all mock paper trades and logs!")

if __name__ == "__main__":
    main()
