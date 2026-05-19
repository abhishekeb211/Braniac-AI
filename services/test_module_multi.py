#!/usr/bin/env python3
"""
Multi-Asset and Multi-Algorithm Evaluation Runner.
Allows testing one core backtesting module (SetupBacktester or WalkForwardBacktest)
across multiple stocks and multiple algorithms/configurations simultaneously.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import random
import sys
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional

import numpy as np
import pandas as pd
from sqlalchemy import select, text, delete
from sqlalchemy.ext.asyncio import AsyncSession

# Ensure project root is on PYTHONPATH
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import get_settings
from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import Asset, OhlcvBar, Feature, TradingSetup, BacktestRun, PatternEvent
from market_ai.features.feature_builder import FeatureBuilder
from market_ai.backtesting.setup_tester import SetupBacktester
from market_ai.backtesting.walk_forward import WalkForwardBacktest

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("test_multi")
settings = get_settings()


def generate_synthetic_bars(asset_id: int, start_date: datetime, end_date: datetime) -> List[Dict[str, Any]]:
    """Generates a realistic random-walk OHLCV dataset for stock backtesting."""
    bars = []
    current_date = start_date
    price = 150.0  # realistic baseline price
    
    # Random walk parameters
    drift = 0.0003  # slightly positive daily drift
    volatility = 0.015  # 1.5% daily volatility
    
    while current_date <= end_date:
        # Skip weekends for equities (Monday=0 to Friday=4)
        if current_date.weekday() >= 5:
            current_date += timedelta(days=1)
            continue
            
        daily_return = np.random.normal(drift, volatility)
        open_p = price
        close_p = price * (1 + daily_return)
        
        # Keep prices reasonable
        high_p = max(open_p, close_p) * (1 + abs(np.random.normal(0.005, 0.003)))
        low_p = min(open_p, close_p) * (1 - abs(np.random.normal(0.005, 0.003)))
        volume = int(np.random.lognormal(14.0, 0.5))  # mean volume around 1.2M
        
        bars.append({
            "asset_id": asset_id,
            "time": current_date,
            "interval": "1d",
            "open": round(open_p, 4),
            "high": round(high_p, 4),
            "low": round(low_p, 4),
            "close": round(close_p, 4),
            "volume": volume,
            "source": "synthetic",
            "adjusted": True
        })
        
        price = close_p
        current_date += timedelta(days=1)
        
    return bars


async def ensure_asset_bars(db: AsyncSession, asset: Asset) -> int:
    """Ensures at least 300 daily bars exist for the asset, generating synthetic data if empty."""
    # Check current bar count
    result = await db.execute(
        select(OhlcvBar)
        .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == "1d")
        .limit(1)
    )
    first_bar = result.scalar_one_or_none()
    
    if first_bar is not None:
        count_res = await db.execute(
            select(text("COUNT(*)")).select_from(OhlcvBar).where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == "1d")
        )
        count = count_res.scalar() or 0
        if count >= 250:
            logger.info(f"Asset {asset.internal_symbol} has {count} real/existing bars in database.")
            return count

    # Clean any stale/partial bars
    await db.execute(
        delete(OhlcvBar).where(OhlcvBar.asset_id == asset.id)
    )
    await db.commit()

    logger.info(f"Asset {asset.internal_symbol} is empty/insufficient. Generating 350 synthetic daily bars...")
    end_date = datetime.now(timezone.utc)
    start_date = end_date - timedelta(days=450)
    
    bars_dict = generate_synthetic_bars(asset.id, start_date, end_date)
    
    # Bulk insert bars
    for b in bars_dict:
        db.add(OhlcvBar(**b))
    await db.commit()
    logger.info(f"Successfully generated and inserted {len(bars_dict)} bars for {asset.internal_symbol}.")
    return len(bars_dict)


async def ensure_test_setups(db: AsyncSession, asset: Asset, algo_names: List[str], from_date: datetime, to_date: datetime):
    """Ensures there are several validated TradingSetups in the database for backtesting."""
    for algo in algo_names:
        # Check if setups already exist
        res = await db.execute(
            select(TradingSetup)
            .where(
                TradingSetup.asset_id == asset.id,
                TradingSetup.template_name == algo,
                TradingSetup.status == "validated"
            )
            .limit(1)
        )
        if res.scalar_one_or_none() is not None:
            continue
            
        logger.info(f"Seeding validated trading setups for {asset.internal_symbol} - {algo}...")
        
        # Load some bars to get realistic prices and times
        bars_res = await db.execute(
            select(OhlcvBar)
            .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == "1d")
            .order_by(OhlcvBar.time.asc())
        )
        bars = bars_res.scalars().all()
        if len(bars) < 200:
            continue
            
        # Select 8 points spread out across the middle part of the dataset to launch setups
        setup_indices = [int(len(bars) * p) for p in [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]]
        
        for idx in setup_indices:
            bar = bars[idx]
            close_price = float(bar.close)
            
            # Determine direction from algorithm name or random
            is_bullish = "double_bottom" in algo or "bullish" in algo or "hammer" in algo or "bull_flag" in algo
            
            if is_bullish:
                entry = close_price
                sl = close_price * 0.96  # 4% stop loss
                target = close_price * 1.08  # 8% target (2.0 RRR)
            else:
                entry = close_price
                sl = close_price * 1.04  # 4% stop loss
                target = close_price * 0.92  # 8% target (2.0 RRR)
                
            setup = TradingSetup(
                asset_id=asset.id,
                template_name=algo,
                status="validated",
                checklist_score=random.randint(5, 8),
                star_rating=5,
                entry_price=entry,
                stop_loss=sl,
                target_1=target,
                rrr=2.0,
                confidence=0.8,
                created_at=bar.time
            )
            db.add(setup)
            
        await db.commit()
    logger.info(f"Seeding of setups completed for {asset.internal_symbol}.")


async def run_setup_backtester_flow(db: AsyncSession, assets: List[Asset], algos: List[str]) -> List[Dict[str, Any]]:
    """Runs SetupBacktester across multiple assets and multiple checklist algorithms."""
    results = []
    backtester = SetupBacktester(db, slippage_pct=0.001, brokerage_pct=0.0005)
    
    from_date = datetime.now(timezone.utc) - timedelta(days=365)
    to_date = datetime.now(timezone.utc)
    
    for asset in assets:
        logger.info(f"=== Starting SetupBacktester evaluation for asset: {asset.internal_symbol} ===")
        # Ensure bars exist
        await ensure_asset_bars(db, asset)
        
        # Seed test setups if not present
        await ensure_test_setups(db, asset, algos, from_date, to_date)
        
        for algo in algos:
            logger.info(f"Running backtest for setup template: {algo} on {asset.internal_symbol}...")
            run = await backtester.run_backtest(
                asset_id=asset.id,
                template_name=algo,
                from_date=from_date,
                to_date=to_date,
                timeframe="1d"
            )
            
            if run and run.metrics:
                m = run.metrics
                results.append({
                    "asset": asset.internal_symbol,
                    "algo": algo,
                    "trades": m.get("total_trades", 0),
                    "win_rate": m.get("win_rate", 0.0),
                    "profit_factor": m.get("profit_factor", 0.0),
                    "expectancy": m.get("expectancy", 0.0),
                    "max_drawdown": m.get("max_drawdown_units", 0.0),
                    "eligible": run.promote_eligible
                })
                logger.info(f"SUCCESS: {asset.internal_symbol} - {algo} completed with WR: {m.get('win_rate'):.2%} and PF: {m.get('profit_factor'):.2f}")
            else:
                results.append({
                    "asset": asset.internal_symbol,
                    "algo": algo,
                    "trades": 0,
                    "win_rate": 0.0,
                    "profit_factor": 0.0,
                    "expectancy": 0.0,
                    "max_drawdown": 0.0,
                    "eligible": False
                })
                logger.warning(f"No setups found or evaluated for {asset.internal_symbol} - {algo}.")
                
    return results


async def run_walk_forward_flow(db: AsyncSession, assets: List[Asset], models: List[str]) -> List[Dict[str, Any]]:
    """Runs WalkForwardBacktest across multiple assets and multiple machine learning models."""
    results = []
    
    for asset in assets:
        logger.info(f"=== Starting WalkForwardBacktest evaluation for asset: {asset.internal_symbol} ===")
        # Ensure bars exist
        await ensure_asset_bars(db, asset)
        
        # Build features inside DB for asset
        logger.info(f"Building features for {asset.internal_symbol}...")
        builder = FeatureBuilder(db)
        await builder.build_and_store(asset, lookback_days=400, overwrite=True)
        
        feature_df = await builder.load_wide(asset)
        if feature_df.empty or len(feature_df) < 100:
            logger.warning(f"Insufficient feature data for {asset.internal_symbol} (got {len(feature_df)} rows). Skipping.")
            for m_name in models:
                results.append({
                    "asset": asset.internal_symbol,
                    "model": m_name,
                    "accuracy": 0.0,
                    "f1": 0.0,
                    "sharpe": 0.0,
                    "max_drawdown": 0.0,
                    "win_rate": 0.0,
                })
            continue
            
        for m_name in models:
            logger.info(f"Running ML backtest model: {m_name} on {asset.internal_symbol}...")
            
            if m_name == "lgbm":
                from market_ai.models.lgbm_model import LGBMModel
                model = LGBMModel(asset_type=asset.asset_type)
            elif m_name == "catboost":
                from market_ai.models.catboost_model import CatBoostModel
                model = CatBoostModel(asset_type=asset.asset_type)
            else:
                logger.error(f"Unsupported model name: {m_name}")
                continue
                
            # Run expanding window backtester
            tester = WalkForwardBacktest(model, model_name=m_name)
            # Run in thread pool as optuna / lightgbm are CPU heavy
            try:
                summary = await asyncio.to_thread(
                    tester.run,
                    feature_df,
                    n_splits=3,
                    min_train_size=150
                )
                results.append({
                    "asset": asset.internal_symbol,
                    "model": m_name,
                    "accuracy": summary.mean_accuracy,
                    "f1": summary.mean_f1,
                    "sharpe": summary.mean_sharpe,
                    "max_drawdown": summary.mean_max_drawdown,
                    "win_rate": summary.mean_win_rate,
                })
                logger.info(f"SUCCESS: {asset.internal_symbol} - {m_name} completed. Accuracy: {summary.mean_accuracy:.2%}, Sharpe: {summary.mean_sharpe:.2f}")
            except Exception as exc:
                logger.exception(f"Walk-forward failed for {asset.internal_symbol} - {m_name}: {exc}")
                results.append({
                    "asset": asset.internal_symbol,
                    "model": m_name,
                    "accuracy": 0.0,
                    "f1": 0.0,
                    "sharpe": 0.0,
                    "max_drawdown": 0.0,
                    "win_rate": 0.0,
                })
                
    return results


def print_setup_table(results: List[Dict[str, Any]]):
    """Prints a beautiful summary table of Checklist Backtester results."""
    print("\n" + "=" * 105)
    print(f"{'CHECKLIST BACKTEST SUMMARY REPORT':^105}")
    print("=" * 105)
    print(f"{'Asset Symbol':<20} | {'Algorithm Setup':<30} | {'Trades':<8} | {'Win Rate':<10} | {'PF':<8} | {'MDD':<8} | {'Promote?'}")
    print("-" * 105)
    
    for r in results:
        trades = r['trades']
        wr_str = f"{r['win_rate']:.1%}" if trades > 0 else "N/A"
        pf_str = f"{r['profit_factor']:.2f}" if trades > 0 else "N/A"
        mdd_str = f"{r['max_drawdown']:.2f}" if trades > 0 else "N/A"
        eligible_str = "ELIGIBLE (PROMOTED)" if r['eligible'] else "REJECTED (FAILED)"
        
        print(f"{r['asset']:<20} | {r['algo']:<30} | {trades:<8} | {wr_str:<10} | {pf_str:<8} | {mdd_str:<8} | {eligible_str}")
        
    print("=" * 105 + "\n")


def print_ml_table(results: List[Dict[str, Any]]):
    """Prints a beautiful summary table of Machine Learning Backtest results."""
    print("\n" + "=" * 105)
    print(f"{'MACHINE LEARNING WALK-FORWARD SUMMARY REPORT':^105}")
    print("=" * 105)
    print(f"{'Asset Symbol':<25} | {'Model Family':<15} | {'Accuracy':<12} | {'F1-Score':<12} | {'Sharpe':<12} | {'Win Rate':<12} | {'Max DD'}")
    print("-" * 105)
    
    for r in results:
        acc_str = f"{r['accuracy']:.1%}" if r['accuracy'] > 0 else "N/A"
        f1_str = f"{r['f1']:.1%}" if r['f1'] > 0 else "N/A"
        sharpe_str = f"{r['sharpe']:.2f}" if r['sharpe'] != 0 else "N/A"
        wr_str = f"{r['win_rate']:.1%}" if r['win_rate'] > 0 else "N/A"
        mdd_str = f"{r['max_drawdown']:.2%}" if r['max_drawdown'] != 0 else "N/A"
        
        print(f"{r['asset']:<25} | {r['model']:<15} | {acc_str:<12} | {f1_str:<12} | {sharpe_str:<12} | {wr_str:<12} | {mdd_str}")
        
    print("=" * 105 + "\n")


async def main():
    parser = argparse.ArgumentParser(description="Test and evaluate core backtesting modules with multiple assets and algos.")
    parser.add_argument(
        "--module",
        choices=["setup_backtester", "walk_forward"],
        default="setup_backtester",
        help="Core backtesting module to run (default: setup_backtester)"
    )
    parser.add_argument(
        "--assets",
        default="CRYPTO_BTC_USDT,CRYPTO_ETH_USDT,US_EQ_AAPL,INDIA_EQ_RELIANCE",
        help="Comma-separated list of asset symbols to run evaluation on"
    )
    parser.add_argument(
        "--algos",
        default="anish_style_double_bottom,anish_style_bullish_engulfing,anish_style_double_top",
        help="Comma-separated checklist algorithms to evaluate (for setup_backtester)"
    )
    parser.add_argument(
        "--models",
        default="lgbm,catboost",
        help="Comma-separated model families to evaluate (for walk_forward)"
    )
    args = parser.parse_args()

    # Parse inputs
    requested_assets = [s.strip() for s in args.assets.split(",")]
    requested_algos = [s.strip() for s in args.algos.split(",")]
    requested_models = [s.strip() for s in args.models.split(",")]

    async with AsyncSessionLocal() as db:
        # Load asset objects from DB
        stmt = select(Asset).where(Asset.internal_symbol.in_(requested_assets))
        res = await db.execute(stmt)
        assets = res.scalars().all()
        
        if not assets:
            logger.error(f"None of the requested assets {requested_assets} were found in the database. Run seed_assets.py first.")
            sys.exit(1)
            
        found_symbols = [a.internal_symbol for a in assets]
        missing_symbols = set(requested_assets) - set(found_symbols)
        if missing_symbols:
            logger.warning(f"Following requested assets not found in DB: {missing_symbols}")

        if args.module == "setup_backtester":
            results = await run_setup_backtester_flow(db, assets, requested_algos)
            print_setup_table(results)
        elif args.module == "walk_forward":
            results = await run_walk_forward_flow(db, assets, requested_models)
            print_ml_table(results)


if __name__ == "__main__":
    asyncio.run(main())
