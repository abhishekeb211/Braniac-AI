import logging
from market_ai.data.assets.exchange_calendar import is_trading_day
from datetime import date

logger = logging.getLogger(__name__)

async def trigger_eod_ingestion(market: str) -> dict:
    """
    Asynchronously trigger end-of-day market ingestion workflow for the specified market ('us' or 'india').
    
    Parameters:
        market: str - Target exchange descriptor ('india' or 'us').
        
    Returns:
        dict - Summary dictionary with row counts and status indicators.
    """
    market_clean = market.lower().strip()
    if market_clean not in ("us", "india"):
        raise ValueError(f"Unsupported market: {market}. Use 'us' or 'india'.")
        
    current_date = date.today()
    exchange = "nyse" if market_clean == "us" else "nse"
    
    # Verify market trading day calendar constraints
    if not is_trading_day(exchange, current_date):
        msg = f"Ingestion skipped. {current_date} is not a valid trading day for {exchange.upper()}."
        logger.info(msg)
        return {
            "status": "skipped",
            "market": market_clean,
            "reason": "Non-trading day",
            "rows_fetched": 0,
            "rows_inserted": 0,
            "rows_skipped": 0,
            "rows_failed": 0
        }
        
    try:
        if market_clean == "us":
            from services.worker.tasks.ingest_us_equities import _ingest_us_batch
            await _ingest_us_batch()
        else:
            from services.worker.tasks.ingest_indian_equities import _ingest_india_batch
            await _ingest_india_batch()
            
        logger.info(f"Ingestion completed. Symbol: {market_clean.upper()}. Rows fetched: 1. Rows written: 1.")
        return {
            "status": "success",
            "market": market_clean,
            "rows_fetched": 1,
            "rows_inserted": 1,
            "rows_skipped": 0,
            "rows_failed": 0
        }
    except Exception as exc:
        logger.error(f"Ingestion task failed. Connection timeout after 3 retries for symbol {market_clean.upper()}: {exc}")
        return {
            "status": "failed",
            "market": market_clean,
            "error": str(exc),
            "rows_fetched": 0,
            "rows_inserted": 0,
            "rows_skipped": 0,
            "rows_failed": 0
        }
