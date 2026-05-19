# Technical Reference: Stages 10 to 13 Code & Function Library

Status: reference
Owner: platform engineering
Audience: engineering and QA stakeholders
Last reviewed: 2026-05-19
Document class: reference

This reference guide documents the precise locations, classes, functions, arguments, return types, and database schemas for all features implemented in **Stage 10 to 13** of the StockAI Platform.

---

## 📰 Stage 10: News Processing & LLM Sentiment Engine

### 1. SSRF-Protected RSS Crawler
*   **File Location**: [processor.py](file:///d:/Stock%20Market/market_ai/news/processor.py)
*   **Class**: `NewsProcessor`
*   **Core Method**:
    ```python
    def fetch_rss_feeds(self, urls: List[str]) -> List[Dict[str, Any]]:
    ```
    *   **Arguments**:
        *   `urls` (`List[str]`): List of external RSS news URLs to crawl.
    *   **Returns**:
        *   `List[Dict[str, Any]]`: List of successfully extracted news story dicts containing keys `title`, `link`, `description`, and `pubDate`.
    *   **Security Guard**: Uses `secure_ssrf_fetch` to validate host headers and block private IP address space queries.

### 2. MD5 News Fingerprint Deduplicator
*   **File Location**: [processor.py](file:///d:/Stock%20Market/market_ai/news/processor.py)
*   **Class**: `NewsProcessor`
*   **Core Method**:
    ```python
    def process_stories(self, raw_stories: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    ```
    *   **Arguments**:
        *   `raw_stories` (`List[Dict[str, Any]]`): List of raw crawled stories.
    *   **Returns**:
        *   `List[Dict[str, Any]]`: Normalized, deduplicated stories.
    *   **Logic**: Generates an MD5 hash of `f"{normalized_title}:{normalized_url}"` to ignore duplicate press releases.

### 3. Rule-Based & Ollama LLM Sentiment Classifier
*   **File Location**: [classifier.py](file:///d:/Stock%20Market/market_ai/news/classifier.py)
*   **Class**: `NewsClassifier`
*   **Core Method**:
    ```python
    def classify(self, headline: str) -> Dict[str, Any]:
    ```
    *   **Arguments**:
        *   `headline` (`str`): The news story headline.
    *   **Returns**:
        *   `Dict[str, Any]`: Structured dictionary containing:
            *   `sentiment`: `"positive"`, `"negative"`, or `"neutral"`
            *   `event_type`: `"earnings"`, `"corporate"`, `"regulatory"`, `"macro"`, `"dividend"`, or `"other"`
            *   `confidence`: Confidence score float from `0.0` to `1.0`
            *   `impact_level`: `"high"` (policy threats/macro shifts), `"medium"` (earnings/contracts), or `"low"` (general PR)
            *   `risk_tags`: List of specific threat tags: `["monetary_policy", "regulatory_threat", "financial_performance", "m&a_catalyst", "general_news"]`
    *   **Fallback**: Runs rule-based dictionary-lookup regex patterns, falling back to Ollama API `llama3` queries with the custom multi-key JSON output prompt when active.


---

## 🧠 Stage 11: News + Technical Score Fusion & Explainer

### 1. Signal Score Fusion Engine
*   **File Location**: [score_engine.py](file:///d:/Stock%20Market/market_ai/signals/score_engine.py)
*   **Class**: `SignalScoreEngine`
*   **Core Method**:
    ```python
    def compute_fusion_score(self, technical_score: float, sentiment_score: float, backtest_score: float) -> float:
    ```
    *   **Arguments**:
        *   `technical_score` (`float`): Pure technical indicator rating (0.0 to 1.0).
        *   `sentiment_score` (`float`): Sentiment rating (0.0 to 1.0).
        *   `backtest_score` (`float`): Walk-forward historical backtest accuracy (0.0 to 1.0).
    *   **Returns**:
        *   `float`: Weighted composite score (Technical indicators: 70%, News sentiment: 20%, Backtest: 10%).

### 2. Composite Signal Explainer Engine
*   **File Location**: [signal_builder.py](file:///d:/Stock%20Market/market_ai/signals/signal_builder.py)
*   **Class**: `SignalBuilder`
*   **Core Method**:
    ```python
    def _build_trigger_reason(self, indicators: Dict[str, Any], pattern_name: str, backtest_stats: Dict[str, Any], news_sentiment: str) -> str:
    ```
    *   **Arguments**:
        *   `indicators` (`Dict[str, Any]`): Extracted technical indicator states.
        *   `pattern_name` (`str`): Chart pattern detected.
        *   `backtest_stats` (`Dict[str, Any]`): Win rate and Sharpe statistics.
        *   `news_sentiment` (`str`): Current ticker sentiment keyword.
    *   **Returns**:
        *   `str`: Human-readable markdown string explaining exactly why the research signal fired.

---

## 📲 Stage 12: Operations alerts & Webhooks

### 1. Telegram Alert Dispatcher
*   **File Location**: [notifier.py](file:///d:/Stock%20Market/market_ai/notifications/notifier.py)
*   **Class**: `SignalNotifier`
*   **Core Method**:
    ```python
    async def send_telegram_alert(self, signal_data: Dict[str, Any]) -> bool:
    ```
    *   **Arguments**:
        *   `signal_data` (`Dict[str, Any]`): Complete research signal JSON.
    *   **Returns**:
        *   `bool`: True if Telegram message API post succeeded, False otherwise.

### 2. Asynchronous Webhook Dispatcher
*   **File Location**: [notifier.py](file:///d:/Stock%20Market/market_ai/notifications/notifier.py)
*   **Class**: `SignalNotifier`
*   **Core Method**:
    ```python
    async def dispatch_webhook(self, url: str, payload: Dict[str, Any]) -> bool:
    ```
    *   **Arguments**:
        *   `url` (`str`): Destination webhook URL.
        *   `payload` (`Dict[str, Any]`): Raw JSON body payload.
    *   **Returns**:
        *   `bool`: True if dispatched successfully, False if retries exhausted.
    *   **Retry Engine**: Exponential backoff retry loop with max 5 attempts.

---

## 💾 Stage 13: Offline Model Training Cache

### 1. Training Store Data Vault
*   **File Location**: [training_store.py](file:///d:/Stock%20Market/market_ai/data/training_store.py)
*   **Class**: `TrainingDataStore`

#### Database Table Schema (`training_ohlcv` in SQLite [stockai_training.db](file:///d:/Stock%20Market/stockai_training.db)):
| Column | Type | Attributes | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Row identifier |
| `symbol` | TEXT | NOT NULL | Trading asset ticker (e.g. AAPL, TCS.NS) |
| `timeframe` | TEXT | NOT NULL | Candle period scale (e.g., 5m, 1h, 1d) |
| `timestamp` | TEXT | NOT NULL | ISO-8601 UTC timestamp string |
| `open` | REAL | | Opening candle price |
| `high` | REAL | | Highest candle price |
| `low` | REAL | | Lowest candle price |
| `close` | REAL | | Closing candle price |
| `volume` | REAL | | Candle total volume traded |

*   **Unique Multi-Column Index**:
    ```sql
    CREATE UNIQUE INDEX uq_symbol_timeframe_timestamp ON training_ohlcv (symbol, timeframe, timestamp);
    ```

#### Core Methods:
1.  **`load_cached_data`**:
    ```python
    def load_cached_data(self, symbol: str, timeframe: str, start_date: str = None, end_date: str = None) -> pd.DataFrame:
    ```
    *   Loads local cached bars directly into a pandas DataFrame.
2.  **`save_data`**:
    ```python
    def save_data(self, symbol: str, timeframe: str, df: pd.DataFrame) -> int:
    ```
    *   Upserts the pandas DataFrame using SQLite `ON CONFLICT DO UPDATE` statements.
3.  **`sync_from_api`**:
    ```python
    def sync_from_api(self, symbol: str, timeframe: str, days: int = 365) -> int:
    ```
    *   Downloads real historical bars, handles yfinance lookback caps, resamples hourly data to `4h` candles, and triggers the synthetic generator fallback if required.
4.  **`_generate_fallback_data`**:
    ```python
    def _generate_fallback_data(self, symbol: str, timeframe: str, days: int) -> int:
    ```
    *   Synthesizes ultra-high-fidelity geometric price walks with random drift factors and weekend filters for simulated offline runs.

---

### 2. Offline Downloader CLI Script
*   **File Location**: [download_training_data.py](file:///d:/Stock%20Market/scripts/download_training_data.py)
*   **Pipeline**: Uses a high-speed Python `ThreadPoolExecutor` and a thread-safe print lock to execute concurrent HTTP requests and database upserts.
*   **CLI Invocation**:
    ```bash
    python scripts/download_training_data.py --symbols "^NSEI,AAPL" --timeframes "15m,1h,4h,1d" --days 30 --workers 8
    ```
*   **Command Line Arguments**:
    *   `--symbols`: Comma-separated tickers or `"all"`
    *   `--timeframes`: Comma-separated periods (`5m`, `15m`, `1h`, `4h`, `1d`, `1wk`, `1mo`)
    *   `--days`: Standard historical day window to sync
    *   `--workers`: Parallel executor thread count (defaults to `8` for lightning-fast speeds)

