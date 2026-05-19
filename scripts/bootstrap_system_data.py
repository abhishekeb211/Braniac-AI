#!/usr/bin/env python3
import sys
import os

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from services.worker.tasks.bootstrap_history import bootstrap_all_assets_from_inception
from market_ai.data.assets.symbol_registry import ALL_ASSETS

def main():
    print(f"🚀 Initializing System-Wide Bootstrap for {len(ALL_ASSETS)} assets...")
    print("This will fetch historical OHLCV data for all timeframes and cache them permanently.")
    print("Operation may take several minutes depending on network speed.")
    
    # We call it directly here so it runs in this process (synchronously)
    # If run via docker exec on the worker container, this is perfect.
    result = bootstrap_all_assets_from_inception()
    
    print("\n✅ Bootstrap Complete!")
    print(f"Status: {result.get('status')}")
    print(f"Total Bars Saved: {result.get('total_saved')}")

if __name__ == "__main__":
    main()
