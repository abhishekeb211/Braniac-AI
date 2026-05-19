import requests

url = "https://query1.finance.yahoo.com/v8/finance/chart/AAPL"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}
params = {
    "range": "4mo",
    "interval": "1d"
}

try:
    resp = requests.get(url, headers=headers, params=params, timeout=10)
    print("Status Code:", resp.status_code)
    data = resp.json()
    print("Result Keys:", data.keys() if data else "None")
    if "chart" in data and "result" in data["chart"] and data["chart"]["result"]:
        result = data["chart"]["result"][0]
        indicators = result["indicators"]["quote"][0]
        timestamps = result["timestamp"]
        print("Success! Number of bars:", len(timestamps))
    else:
        print("No chart data in response:", data)
except Exception as e:
    print("Failed to fetch:", e)
