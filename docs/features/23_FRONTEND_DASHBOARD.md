# Feature 23: Frontend Dashboard (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The StockAI Frontend Dashboard is a fully responsive, single-page web application built with **Vanilla JavaScript (ES6+)** and **Vanilla CSS**. It entirely avoids heavy frameworks like React or Vue in favor of raw performance and direct DOM manipulation. The UI employs a premium **"Glassmorphism"** aesthetic tailored for financial analysts, featuring interactive charts, real-time data tables, and dynamic visual indicators.

---

## Architecture & Data Flow

```mermaid
graph TD
    BROWSER[Client Browser] -->|Static Assets| NGINX[Nginx :3005]
    BROWSER -->|REST API Calls| NGINX
    NGINX -->|Reverse Proxy /api/| API[FastAPI :8000]
    API --> DB[(TimescaleDB)]
    API -->|JSON Data| BROWSER
    BROWSER -->|DOM Update| UI[Glassmorphic UI]
```

---

## Detailed Configuration Specifications

### Design System (CSS Tokens)

The entire application relies on a strict set of CSS variables defined in `:root`.

```css
:root {
    /* Color Palette */
    --bg-dark: #0f172a; /* Slate 900 */
    --text-main: #f8fafc; /* Slate 50 */
    --text-muted: #94a3b8; /* Slate 400 */
    
    /* Functional Colors */
    --bullish: #10b981; /* Emerald 500 */
    --bearish: #ef4444; /* Red 500 */
    --accent: #3b82f6; /* Blue 500 */
    --warning: #f59e0b; /* Amber 500 */

    /* Glassmorphism */
    --glass-bg: rgba(30, 41, 59, 0.6);
    --glass-border: rgba(255, 255, 255, 0.08);
    --glass-blur: blur(16px);
    
    /* Typography */
    --font-sans: 'Inter', system-ui, -apple-system, sans-serif;
    --font-mono: 'JetBrains Mono', 'Fira Code', monospace;
}
```

### Layout Grid

The layout uses a fixed CSS Grid, ensuring the sidebar and header never scroll, while the main content area scrolls independently.

```css
.app-container {
    display: grid;
    grid-template-columns: 240px 1fr;
    grid-template-rows: 64px 1fr;
    height: 100vh;
    overflow: hidden;
}
```

---

## Code-Level Implementation Details

### Source File: `services/frontend/app.js`

To maintain performance without a Virtual DOM, the application uses template literals and granular DOM updates.

```javascript
// State Management
const state = {
    currentView: 'dashboard',
    assets: [],
    activeSymbol: 'US_EQ_AAPL',
    apiLatency: 0
};

// API Wrapper
async function fetchAPI(endpoint, options = {}) {
    const startTime = performance.now();
    try {
        // Nginx proxies /api/v1 to the backend container
        const response = await fetch(`/api/v1${endpoint}`, {
            ...options,
            headers: {
                'Authorization': `Bearer ${sessionStorage.getItem('token')}`,
                'Content-Type': 'application/json'
            }
        });
        
        if (response.status === 401) handleUnauthorized();
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        
        state.apiLatency = Math.round(performance.now() - startTime);
        updateLatencyIndicator();
        
        return await response.json();
    } catch (err) {
        showToast(`API Error: ${err.message}`, 'error');
        return null;
    }
}

// Granular DOM Update (Avoids innerHTML re-renders of the whole page)
function updatePriceTicker(price, change) {
    const tickerEl = document.getElementById('priceTicker');
    const colorClass = change >= 0 ? 'text-bullish' : 'text-bearish';
    
    tickerEl.textContent = `$${price.toFixed(2)}`;
    tickerEl.className = `font-mono text-2xl font-bold ${colorClass}`;
    
    // Micro-animation trigger
    tickerEl.classList.add('flash-update');
    setTimeout(() => tickerEl.classList.remove('flash-update'), 300);
}
```

---

## API & Data Contracts

The frontend expects a standardized error format from the backend.

**Error Response Schema:**
```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Invalid timeframe specified.",
    "details": ["Timeframe must be one of: 1d, 1wk, 1mo"]
  }
}
```

---

## UI / UX Design Specifications

### Micro-Animations & Feedback

To make the app feel premium, interactions require visual feedback.

1. **Button Hover:** `transform: translateY(-1px); box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);`
2. **Button Active (Click):** `transform: translateY(0); scale: 0.98;`
3. **Data Update Flash:** When a live price updates, the cell background briefly flashes `rgba(255,255,255,0.2)` and fades out over 300ms using a CSS transition.
4. **Skeleton Loaders:** Before API data arrives, tables render rows with a sweeping gradient animation (`animation: shimmer 1.5s infinite linear`) to indicate loading without freezing the UI.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **JavaScript Bundle Size:** Currently, `app.js` is a single monolithic file. **Improvement:** Implement ES6 modules (`type="module"`) to split the code into logical chunks (`api.js`, `chart.js`, `views.js`). Set up a lightweight bundler like Vite to minify and obfuscate the code for production, while preserving the "no-framework" ethos.
2. **Charting Library:** If the native Canvas API implementation becomes too complex to maintain (e.g., adding panning, zooming, and drawing tools). **Improvement:** Migrate strictly the charting component to **Lightweight Charts by TradingView**, which is framework-agnostic, extremely fast, and heavily optimized for financial data.

### UI/UX Roadmap

1. **Keyboard Shortcuts:** Financial analysts rely heavily on keyboards. **Improvement:** Add a global event listener mapping keys to actions (e.g., `Ctrl+K` opens a command palette to quickly switch symbols, `/` focuses the search bar, `Esc` closes modals).
