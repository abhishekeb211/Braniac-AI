import requests
import json
import time

def main():
    api_base = "http://localhost:3005/api/v1"
    
    # 1. Register NFLX
    print("Registering NFLX asset...")
    nflx_payload = {
        "internal_symbol": "US_EQ_NFLX",
        "display_symbol": "NFLX",
        "asset_type": "equity_us",
        "exchange": "NASDAQ",
        "currency": "USD",
        "country": "US",
        "yahoo_symbol": "NFLX",
        "trading_status": "active"
    }
    try:
        r = requests.post(f"{api_base}/assets/register", json=nflx_payload)
        if r.status_code == 201:
            print("Successfully registered Netflix (NFLX)!")
        elif r.status_code == 409:
            print("Netflix (NFLX) already registered.")
        else:
            print(f"Failed to register NFLX: {r.status_code} - {r.text}")
    except Exception as e:
        print(f"Error registering NFLX: {e}")

    # 2. Register SHIB
    print("\nRegistering SHIB/USDT asset...")
    shib_payload = {
        "internal_symbol": "CRYPTO_SHIB_USDT",
        "display_symbol": "SHIB/USDT",
        "asset_type": "crypto",
        "exchange": "BINANCE",
        "currency": "USDT",
        "ccxt_symbol": "SHIB/USDT",
        "coingecko_id": "shiba-inu",
        "trading_status": "active"
    }
    try:
        r = requests.post(f"{api_base}/assets/register", json=shib_payload)
        if r.status_code == 201:
            print("Successfully registered Shiba Inu (SHIB/USDT)!")
        elif r.status_code == 409:
            print("Shiba Inu already registered.")
        else:
            print(f"Failed to register SHIB: {r.status_code} - {r.text}")
    except Exception as e:
        print(f"Error registering SHIB: {e}")

    # 3. Enable Auto Trading Bot (just in case)
    print("\nEnabling Auto Trading Bot...")
    try:
        r = requests.post(f"{api_base}/paper-trades/auto-bot/toggle", json={"active": True})
        if r.status_code == 200:
            print("Successfully toggled auto-bot state to ENABLED!")
        else:
            print(f"Failed to toggle auto-bot: {r.status_code} - {r.text}")
    except Exception as e:
        print(f"Error toggling auto-bot: {e}")

    # 4. Trigger multiple simulated trades
    print("\nTriggering 5 simulated paper trades...")
    for i in range(5):
        try:
            r = requests.post(f"{api_base}/paper-trades/sim-trigger")
            if r.status_code == 200:
                data = r.json()
                print(f"[{i+1}/5] Triggered simulated trade successfully! Trade ID: {data.get('trade_id')}, Symbol: {data.get('symbol')}, Direction: {data.get('direction')}")
            else:
                print(f"[{i+1}/5] Failed to trigger trade: {r.status_code} - {r.text}")
            time.sleep(1)
        except Exception as e:
            print(f"[{i+1}/5] Error triggering trade: {e}")
            
    print("\nDone simulating actions! Let's take screenshots next.")

if __name__ == "__main__":
    main()
