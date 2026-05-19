import sys
import os
from datetime import date, timedelta

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import yfinance as yf
import pandas as pd
from market_ai.features.technical import compute_indicators
from market_ai.strategies.setup_engine import SetupEngine

def test_asset(symbol, asset_type):
    print(f"\n=== Testing {symbol} ({asset_type}) ===")
    
    # Fetch data
    end = date.today()
    start = end - timedelta(days=400) # 400 days of data to ensure enough for EMA 200
    print(f"Fetching data from {start} to {end}...")
    try:
        df = yf.download(symbol, start=start, end=end)
    except Exception as e:
        print(f"Failed to fetch data: {e}")
        return
    
    if df.empty:
        print(f"No data fetched for {symbol}")
        return
        
    print(f"Fetched {len(df)} rows.")
    
    # Clean columns (sometimes yfinance returns MultiIndex or uppercase)
    df.columns = [c[0].lower() if isinstance(c, tuple) else c.lower() for c in df.columns]
    
    # Compute indicators
    print("Computing indicators...")
    try:
        result = compute_indicators(df, asset_type=asset_type)
        print("Indicators computed successfully.")
        
        # Print some columns to verify
        cols_to_show = ["close", "sma_20", "rsi_14", "bb_upper", "bb_lower"]
        available_cols = [c for c in cols_to_show if c in result.columns]
        print(result[available_cols].tail(2))
        
        # Test Setup Engine logic
        print("Testing Setup Engine logic...")
        # Create a mock bar from the last row
        last_row = result.iloc[-1]
        
        class MockBar:
            def __init__(self, row):
                self.close = row.get("close")
                self.open = row.get("open")
                self.high = row.get("high")
                self.low = row.get("low")
                self.volume = row.get("volume")
                self.time = row.name
                
        bar = MockBar(last_row)
        
        # Convert row to dict for indicators
        ind = last_row.to_dict()
        
        # Instantiate SetupEngine (we don't pass DB since we call evaluate_checklist directly)
        engine = SetupEngine(None) # Pass None as DB
        
        # Call evaluate_checklist
        eval_res = engine.evaluate_checklist("bullish_engulfing", bar, ind)
        print("Setup Evaluation Result:")
        print(f"Score: {eval_res.get('score')}/8")
        print(f"Entry: {eval_res.get('entry_price')}")
        print(f"SL: {eval_res.get('stop_loss')}")
        print(f"Target: {eval_res.get('target_1')}")
        print(f"RRR: {eval_res.get('rrr')}")
        print(f"Checklist: {eval_res.get('checklist')}")
        
    except Exception as e:
        print(f"Error during feature computation/setup eval: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    # Test US Equity
    test_asset("AAPL", "equity_us")
    test_asset("MSFT", "equity_us")
    
    # Test India Equity
    test_asset("RELIANCE.NS", "equity_india")
    test_asset("TCS.NS", "equity_india")
    
    # Test Crypto
    test_asset("BTC-USD", "crypto")
    
    # Test Index
    test_asset("^NSEI", "index_india")
