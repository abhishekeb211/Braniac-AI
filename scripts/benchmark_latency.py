import time
import asyncio
import logging
from datetime import datetime, timezone
from sqlalchemy import select

from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import Asset, OhlcvBar, Signal
from market_ai.signals.signal_builder import SignalBuilder

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("benchmark")

async def run_benchmark(symbol: str = "TCS.NS"):
    """
    Measures E2E latency:
    1. Signal generation for a specific asset.
    2. (Ingestion simulation is assumed completed prior).
    """
    logger.info(f"Starting E2E Latency Benchmark for {symbol}...")
    
    start_time = time.perf_counter()
    
    async with AsyncSessionLocal() as db:
        # 1. Resolve Asset
        asset_result = await db.execute(select(Asset).where(Asset.internal_symbol == symbol))
        asset = asset_result.scalar_one_or_none()
        if not asset:
            logger.error(f"Asset {symbol} not found.")
            return

        # 2. Run Signal Generation Pipeline
        builder = SignalBuilder(db, timeframe="1d")
        builder_start = time.perf_counter()
        result = await builder.build(asset.id, symbol)
        builder_end = time.perf_counter()
        
        total_latency = builder_end - start_time
        pipeline_latency = builder_end - builder_start
        
        logger.info("-" * 40)
        logger.info(f"BENCHMARK RESULTS FOR {symbol}")
        logger.info(f"Total E2E Latency:   {total_latency:.4f}s")
        logger.info(f"Signal Pipeline:    {pipeline_latency:.4f}s")
        logger.info(f"Signal Result:      {result.get('signal')} (Confidence: {result.get('confidence')})")
        logger.info("-" * 40)
        
        if total_latency < 2.0:
            logger.info("✅ Latency target met (< 2s)")
        else:
            logger.warning("❌ Latency target exceeded (> 2s)")

if __name__ == "__main__":
    import sys
    symbol = sys.argv[1] if len(sys.argv) > 1 else "TCS.NS"
    asyncio.run(run_benchmark(symbol))
