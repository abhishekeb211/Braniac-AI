# StockAI Platform: Video Demo Recording Guide & Script

Status: reference
Owner: product and developer relations
Audience: internal demos and stakeholder presentations
Last reviewed: 2026-05-19
Document class: reference

**Target Duration:** 12 to 18 Minutes  
**Focus:** Full feature tour & live trade capture for 10 assets  

This guide provides a comprehensive script, timeline, on-screen actions, and voiceover text to help you record a premium product demonstration video. It is organized into **6 modular segments** that can be recorded individually and spliced together.

---

## 📋 Pre-Recording Checklist
Before you press record, ensure your local workspace is set up:
1. **Docker Stack:** Run `docker compose up --build -d` inside `d:\Stock Market` to ensure all microservices (API, Postgres, Redis, MinIO, MLflow, Flower, Prometheus, Grafana) are active.
2. **Local Database Migrations:** Ensure your DB is fully updated:
   ```bash
   docker compose exec api alembic upgrade head
   ```
3. **LLM Server:** Start Ollama (`ollama serve`) and ensure the LLaMA3 model is downloaded (`ollama pull llama3`) to support news sentiment classification.
4. **Environment Variables:** Double-check that `ENABLE_PAPER_TRADING=true` and `ENABLE_REAL_MONEY_TRADING=false` are set in `.env`.
5. **Clean Screen Layout:** Close private tabs, enable "Dark Mode" in your terminal and browser, and zoom the browser to `110%` for crisp text readability in the video.

---

## 🎬 Video Timeline & Production Script

```mermaid
gantt
    title Video Demo Timeline (15 Minutes)
    dateFormat  m:s
    axisFormat %M:%S
    
    section Core Software
    1. Introduction & Architecture (2:00) :active, 0:00, 2:00
    2. Interactive Dashboard (3:00)     : 2:00, 5:00
    3. Multi-Stock Trade Capture (3:30) : 5:00, 8:30
    
    section Advanced Modules
    4. Backtesting & MLflow (2:30)       : 8:30, 11:00
    5. Caching & CLI Admin (2:00)        : 11:00, 13:00
    6. Infrastructure & DR (2:00)        : 13:00, 15:00
```

---

### Segment 1: Introduction & System Deep Health Check
* **Duration:** 2 Minutes (0:00 - 2:00)
* **Visuals on Screen:** Split screen or quick transition from terminal showing running Docker containers to the FastAPI Swagger UI (`http://localhost:8000/docs`).

#### 🎥 Visual Actions:
1. Start with your terminal open. Run `docker compose ps` to show the active container mesh.
2. Switch to your web browser and open the FastAPI Swagger docs at `http://localhost:8000/docs`.
3. Expand the `/system/health/deep` endpoint and click **"Try it out"** -> **"Execute"**. Scroll down to show the JSON response with connection latency indicators for TimescaleDB, Redis, and MinIO.

#### 🎙️ Narration / Voiceover:
> "Hello and welcome to this end-to-end technical walkthrough of the StockAI Internal Market Research Platform. Today, we're going to demonstrate the entire ecosystem—from data ingestion and technical analysis to advanced multi-agent reasoning, backtesting, and automated trade execution.
>
> As you can see in our terminal, the entire stack is up and running inside a highly orchestrated Docker container mesh. Our core services—including our TimescaleDB database, Celery async workers, Redis message brokers, MinIO S3-compatible storage, MLflow registry, and Grafana monitoring tools—are all healthy.
>
> If we head over to our FastAPI REST backend Swagger interface, we can query our deep system health check. Upon executing this, the system performs live round-trip latency checks to our databases and object stores. Everything is fully integrated and responsive with sub-10ms response times. Now, let's explore our custom user interface."

---

### Segment 2: Interactive Glassmorphic Dashboard
* **Duration:** 3 Minutes (2:00 - 5:00)
* **Visuals on Screen:** The browser viewing the Frontend Dashboard at `http://localhost:3005`.

#### 🎥 Visual Actions:
1. Open the dashboard at `http://localhost:3005`. Point out the beautiful, premium dark HSL colors and glassmorphism cards.
2. Locate the **Asset Selector** dropdown. Click it to show the diverse coverage (US Equities, Indian Equities, Global Indices, and Cryptocurrencies).
3. Select `AAPL` or `BTC/USDT`. Show how the interactive candlestick chart updates instantly.
4. Toggle different **Technical Indicators** on the chart (e.g., click checkboxes for **Bollinger Bands**, **SMA**, and **RSI**).
5. Hover over a candlestick to show the tooltips, and click on **Pattern Detection** markers (e.g., Flag or Double Bottom) to highlight detected candlestick setups.

#### 🎙️ Narration / Voiceover:
> "We are now looking at the StockAI Interactive Dashboard—a public-facing terminal built with clean, modern vanilla JS and CSS. The design embraces a premium glassmorphism aesthetic, tailored specifically for financial analysts who require maximum readability and real-time responsiveness.
>
> On the top-left, we have our asset catalog. StockAI supports a highly-curated list of thirty-five major assets, spanning major US Equities, blue-chip Indian Equities, global macro indices like the S&P 500 and Nifty 50, and major liquid cryptocurrencies.
>
> Let's look at this chart. The dashboard renders high-performance candlestick charts, complete with smooth overlays. We can easily toggle overlays on and off—including our Bollinger Bands, Simple and Exponential Moving Averages, and Volume oscillators.
>
> Below the chart, our Technical Indicators card breaks down oscillators like the Relative Strength Index and MACD, complete with dynamic trend tags. Further down, our pattern recognition engine lists active patterns like flags, triangles, and double bottoms, instantly highlighting them on the candlestick canvas. Let's see how our decision-support engine aggregates this data to capture high-probability setups."

---

### Segment 3: Multi-Stock Trade Capture
* **Duration:** 3.5 Minutes (5:00 - 8:30)
* **Visuals on Screen:** The "AI Alerts Ledger" and "Paper Trades" tabs on the Dashboard.

#### 🎥 Visual Actions:
1. Click the **"AI Alerts Ledger"** tab in the sidebar. Highlight the stream of incoming technical setups.
2. We will now capture trades for **10 specific stocks/cryptos** in sequence to show full coverage.
3. For each of the following assets, search or select them, view the setup card, and click the **"Trade"** button to execute a paper trade. Point out the toast notifications:
   * **Asset 1:** `AAPL` (US Tech) — Click "Trade". Show the 1.5:1 Risk-to-Reward ratio setup card.
   * **Asset 2:** `MSFT` (US Tech) — Click "Trade". Point out the technical Indicators (e.g., RSI Oversold).
   * **Asset 3:** `NVDA` (US Semi) — Click "Trade". Highlight the "Bullish Engulfing" candlestick pattern.
   * **Asset 4:** `TSLA` (US EV) — Click "Trade". Show the entry, stop-loss, and target points.
   * **Asset 5:** `TCS` (India IT) — Click "Trade". View the Indian market state context.
   * **Asset 6:** `RELIANCE` (India Conglomerate) — Click "Trade". Note the High-Confidence Signal.
   * **Asset 7:** `INFY` (India IT) — Click "Trade". Mention how the news sentiment matches.
   * **Asset 8:** `SBIN` (India Bank) — Click "Trade". Point out the Aroon indicator alignment.
   * **Asset 9:** `BTC/USDT` (Crypto Major) — Click "Trade". View the BTC Dominance indicator.
   * **Asset 10:** `ETH/USDT` (Crypto Alt) — Click "Trade". Show the completed 10-stock portfolio.
4. Click the **"Paper Trades"** tab to open the **Trade Tracker & Bot Control** panel. Scroll through the ledger showing all 10 captured trades with their entry prices, buy/sell directions, bot names, and risk profiles.

#### 🎙️ Narration / Voiceover:
> "Now let's move into our core feature: Multi-Stock Trade Capture. StockAI processes raw market features and matches them against our proprietary Anish Singh Thakur-style 8-point checklist and Power of Stocks playbooks.
>
> On our AI Alerts Ledger, the platform displays live, explainable research signals. Each setup is subjected to strict risk-reward validation—our compliance gateway strictly rejects any trade candidate unless the reward-to-risk ratio is at least 1.4 to 1.
>
> Let's build a diversified paper-trading portfolio of ten assets across US Tech, Indian Blue Chips, and Crypto. We will review each setup and route the signal.
>
> First, we select Apple, review its 1.5 Risk-to-Reward setup card, and click 'Trade'. Instantly, a toast notification confirms that the order has been routed and completed. Let's repeat this for Microsoft, Nvidia, and Tesla. Notice how each trade captures precise entry prices, stop-losses, and target prices.
>
> Next, let's capture our Indian equities: TCS, Reliance, Infosys, and State Bank of India. The platform handles localized currency formats and EOD adjustments smoothly.
>
> Finally, we add our major crypto assets: Bitcoin and Ethereum.
>
> Let's switch over to our Paper Trades Tracker and Bot Control view. Here is our Live Execution Ledger! All ten trades have been properly captured, showing the exact timestamp of execution, ticker symbols, trading bot parameters, buy/sell directions, entry levels, and risk profiles. This provides an absolute, unshakeable audit trail of our model's real-time recommendations."

---

### Segment 4: Backtesting Engine & MLflow Model Registry
* **Duration:** 2.5 Minutes (8:30 - 11:00)
* **Visuals on Screen:** The "Backtesting" view on the Dashboard, and the MLflow dashboard (`http://localhost:5001`).

#### 🎥 Visual Actions:
1. Navigate to the **"Backtesting Engine"** tab on the dashboard.
2. Select an asset (e.g., `AAPL`), set a date range (e.g., past 1 year), set transaction costs to `0.05%`, and click **"Run Walk-Forward Backtest"**.
3. Watch the progress bar complete, then scroll down to show the resulting equity curve, win rate stats, and Sharpe ratio.
4. Switch tabs in your browser to MLflow running at `http://localhost:5001`. Point out the active experiments, tracked hyperparameters, loss metrics, and versioned model registry.

#### 🎙️ Narration / Voiceover:
> "Every signal generated by StockAI is backed by automated validation. Our Walk-Forward Backtesting Engine allows researchers to backtest setup rules over historical data while adjusting for realistic costs and slippage.
>
> Let's run a backtest for Apple over the past year. We set our transaction cost model to 0.05% and execute. Within seconds, the engine processes the historical candles, calculates trade exits, and displays our key metrics: a stellar win rate and a Sharpe ratio of 1.8, complete with an interactive equity curve.
>
> Behind the scenes, these models are registered and tracked. If we open our MLflow dashboard at port 5001, we can see our automated training experiments. Every training run tracks hyperparameters, feature importance, loss metrics, and the underlying data pipeline versions. No model is ever deployed to production without human review and registration in our MLflow Model Registry, enforcing strict machine-learning governance."

---

### Segment 5: CLI Offline Training Cache & Auditing
* **Duration:** 2 Minutes (11:00 - 13:00)
* **Visuals on Screen:** Your terminal window (PowerShell or Bash) executing scripts.

#### 🎥 Visual Actions:
1. Open your terminal in the workspace folder.
2. Run the multi-threaded offline training cache downloader command (downscale the symbols to speed up the demo execution):
   ```bash
   python scripts/download_training_data.py --symbols "^NSEI,AAPL,TCS.NS" --timeframes "1d" --days 30
   ```
3. Run the training cache health audit to verify completeness and detect any blocked or stale buckets:
   ```bash
   python scripts/audit_training_cache.py --symbols "^NSEI,AAPL,TCS.NS" --timeframes "1d" --min-rows 10 --max-stale-days 7
   ```
4. Demonstrate the automated cache repair tool:
   ```bash
   python scripts/repair_training_cache.py --symbols "^NSEI,AAPL,TCS.NS" --timeframes "1d" --apply
   ```

#### 🎙️ Narration / Voiceover:
> "StockAI is built to work reliably in isolated, offline development environments. To support model developers, the platform provides a robust CLI training cache system that manages high-volume historical datasets locally in a SQLite training vault.
>
> Let's open our terminal and run our high-performance downloader script. This script utilizes a Python ThreadPoolExecutor to download historical bars concurrently across various assets and candle intervals, writing them directly to our training store.
>
> Next, before we kick off a model training cycle, we run our Training Cache Audit script. This command acts as a strict quality gate, scanning our tables to ensure we have sufficient rows, that the data isn't stale, and that no anomalous gaps exist.
>
> If any duplicate buckets or database constraints are violated, our Repair Training Cache script can be invoked with the '--apply' flag. It instantly canonicalizes the database, merges overlapping buckets, and repairs the schema, ensuring a 100% healthy, offline model-training environment."

---

### Segment 6: Operational Infrastructure & Disaster Recovery
* **Duration:** 2 Minutes (13:00 - 15:00)
* **Visuals on Screen:** Cycle quickly through MinIO (`http://localhost:9001`), Celery Flower (`http://localhost:5555`), and Grafana (`http://localhost:3002`).

#### 🎥 Visual Actions:
1. Open the MinIO console in your browser. Browse to the `stockai-artifacts` bucket and click into the `/backups` directory to show the automated daily database backups.
2. Open Celery Flower dashboard at `http://localhost:5555` to show active workers and completed background ingestion tasks.
3. Open Grafana at `http://localhost:3002` (or Prometheus at `:9090`) to show operational metrics, CPU/memory performance, and FastAPI request metrics.

#### 🎙️ Narration / Voiceover:
> "Finally, let's look at the enterprise-grade operational infrastructure that keeps StockAI resilient in production.
>
> If we open our MinIO Object Storage console, we can inspect our 'stockai-artifacts' bucket. Here, we see our automated database backup scheduler at work. Every day at 3:00 AM UTC, Celery Beat triggers an encrypted database backup, saving our TimescaleDB state directly to S3-compatible cold storage for disaster recovery.
>
> Speaking of asynchronous tasks, our Celery Flower dashboard allows us to monitor our worker queues in real-time. We can track EOD data ingestion, weekly model retrainings, and report generations.
>
> Combined with our Grafana operational dashboards, which pull scraper metrics directly from Prometheus, our ops team has full visibility into API latency, CPU load, and system performance.
>
> This concludes our end-to-end walkthrough of StockAI. We've shown a robust, resilient, and beautiful system built for modern quantitative research and institutional trade-setup identification. Thank you for watching."

---

## 💡 Pro-Tips for a Perfect Video
* **Cursor Highlight:** Use a screen recorder that highlights your cursor clicks (e.g., OBS with a cursor halo or Camtasia) to help the viewer follow along.
* **Volume Control:** Keep your voice energetic and clear. Ensure background noise is minimized.
* **Pacing:** Don't rush through the 10-stock trading section. Take your time to click each 'Trade' button, let the toast notification fade in, and then proceed to the next stock. This demonstrates that the platform handles active trade capture flawlessly.
