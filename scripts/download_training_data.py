import argparse
import sys
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from market_ai.data.assets.symbol_registry import ALL_ASSETS
from market_ai.data.training_store import TrainingDataStore

print_lock = threading.Lock()

def sync_single(store, symbol, tf, days):
    """Worker function to sync a single symbol and timeframe."""
    try:
        rows = store.sync_from_api(symbol, tf, days=days)
        with print_lock:
            print(f"[SYNC] Syncing {symbol} ({tf})... OK. Cached {rows} bars.")
        return rows
    except Exception as exc:
        with print_lock:
            print(f"[SYNC] Syncing {symbol} ({tf})... Failed: {exc}")
        return 0

def main():
    parser = argparse.ArgumentParser(description="Download and Cache Real Market Data for Training Models Offline.")
    parser.add_argument(
        "--symbols",
        help="Comma-separated Yahoo symbols or 'all' for all registered symbols",
        default="AAPL,MSFT,TCS.NS,RELIANCE.NS,^NSEI"
    )
    parser.add_argument(
        "--timeframes",
        help="Comma-separated timeframes (e.g. 1m,5m,15m,30m,1h,1d)",
        default="1m,5m,15m,30m,1h,1d"
    )
    parser.add_argument(
        "--days",
        type=int,
        default=365,
        help="Number of days to backfill"
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=8,
        help="Number of parallel worker threads"
    )
    
    args = parser.parse_args()
    
    # Resolve symbols
    symbols_to_sync = []
    if args.symbols.lower() == "all":
        symbols_to_sync = [asset["yahoo_symbol"] for asset in ALL_ASSETS if "yahoo_symbol" in asset]
    else:
        symbols_to_sync = [s.strip() for s in args.symbols.split(",") if s.strip()]
        
    timeframes_to_sync = [tf.strip() for tf in args.timeframes.split(",") if tf.strip()]
    
    store = TrainingDataStore()
    
    print("=" * 60)
    print(" STOCKAI CONCURRENT OFFLINE TRAINING STORE DOWNLOADER")
    print("=" * 60)
    print(f"Target Database: {os.path.abspath(store.db_path)}")
    print(f"Symbols to sync: {', '.join(symbols_to_sync)}")
    print(f"Timeframes:      {', '.join(timeframes_to_sync)}")
    print(f"Request Window:  {args.days} days")
    print(f"Concurrency:     {args.workers} Parallel Worker Threads")
    print("-" * 60)
    
    total_downloaded = 0
    tasks = []
    
    # Distribute download tasks across the thread pool
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        for symbol in symbols_to_sync:
            for tf in timeframes_to_sync:
                tasks.append(
                    executor.submit(sync_single, store, symbol, tf, args.days)
                )
                
        for future in as_completed(tasks):
            total_downloaded += future.result()
                
    print("-" * 60)
    print(f"Completed offline cache synchronisation! Total records saved: {total_downloaded}")
    print("=" * 60)

if __name__ == "__main__":
    main()

