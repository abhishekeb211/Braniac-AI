# StockAI: Frontend E2E Test Log & UX Analysis

Status: historical record
Owner: frontend engineering
Audience: engineering, QA, and operations stakeholders
Last reviewed: 2026-05-19
Document class: historical

## 🎯 Verification Overview
*   **Test Timestamp:** 2026-05-11 20:30:00 (Local Time)
*   **Browser Env:** Headless Chromium (Docker Context)
*   **Target Origin:** http://localhost:3005
*   **Reverse-Proxy Configuration:** Nginx Bind on Port 80, Proxy `/api/` to `http://api:8000/api/`
*   **Cache-Busting Status:** Active (`app.js?v=1.0.6`)
*   **Overall E2E Status:** **✅ SUCCESS (100% ONLINE)**

---

## 🧭 View Verification Matrix

| Section / Tab | Active ID Selector | Navigation Success | Elements Inspected & Assertions | Status |
| :--- | :--- | :---: | :--- | :---: |
| **Dashboard** | `#dashboardView` | Yes | Clicks `#runBacktestBtn`, verifies stats panel `#backtestResults` becomes visible and updates stats. | ✅ |
| **Registry** | `#registryView` | Yes | Verifies `#assetTable` has records populated from TimescaleDB (US Equities, Indian Equities, Cryptocurrencies). | ✅ |
| **Models** | `#modelsView` | Yes | Verifies `#modelsTable` is visible. Audits training inputs and range parameters. | ✅ |
| **Automation** | `#automationView` | Yes | Locates active bot list and emergency global kill switch button `#globalKillSwitchBtn`. | ✅ |
| **AI Alerts** | `#alertsView` | Yes | Verifies live breakout triggers and signal breakouts are correctly listed in the active alert log. | ✅ |
| **Paper Trades** | `#paperTradesView` | Yes | Scorecard indicators are active. Verified manual trigger execution and ledger updates. | ✅ |
| **AI Reports** | `#reportsView` | Yes | Inspects generated intelligence summaries and PDF assets list. | ✅ |
| **System Ops** | `#systemView` | Yes | Reads real-time connection latencies (PostgreSQL: 6ms, Redis: 5ms, MinIO: 17ms) representing perfect network metrics. | ✅ |

---

## 🎨 Design Aesthetics & UX Evaluation

*   **Glassmorphic Design Polish:** Verified. Blur depths, border borders, dark background transparency profiles, and visual hierarchies meet premium aesthetic guidelines.
*   **Micro-Animations & Transitions:** Verified. Tab switches are instantaneous, and interactive buttons (hover states, click animations) react immediately and smoothly.
*   **Dark/Light Toggle Performance:** Verified. Smooth transition from cyberpunk dark mode to a polished light mode context without any unreadable contrast anomalies.
*   **Responsive Scaling Grid:** Verified. Table contents and scorecard grids resize automatically across dynamic width windows without overlapping or breaking layout.

---

## 🔒 Resolved Vulnerabilities & Structural Improvements

1.  **Endpoint Port Desynchronization [RESOLVED]:**
    *   *Issue:* Frontend made direct requests to `http://127.0.0.1:8000` which was blocked by CORS and inaccessible within the isolated browser test sandboxes.
    *   *Resolution:* Shifted `API_BASE` in `app.js` to a relative `/api/v1` path, routing all API traffic through the origin port `3005`.
2.  **Reverse Proxy Integration [RESOLVED]:**
    *   *Issue:* The standard Nginx static setup in the frontend container had no reverse-proxy capabilities.
    *   *Resolution:* Wrote a custom `nginx.conf` matching location `/api/` and proxying internally to `http://api:8000/api/` inside the Docker private-network. Mounted this config to `/etc/nginx/conf.d/default.conf`.
3.  **Client Browser Caching Bypass [RESOLVED]:**
    *   *Issue:* Browser caching model held onto the previous version of `app.js` which contained absolute paths.
    *   *Resolution:* Incremented cache-busting version parameter inside `index.html` from `?v=1.0.5` to `?v=1.0.6`.
