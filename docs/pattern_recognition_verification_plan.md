# StockAI Automated Pattern Recognition End-to-End (E2E) Verification Plan

Status: reference
Owner: quantitative engineering
Audience: engineering, QA, and governance stakeholders
Last reviewed: 2026-05-19
Document class: reference

**Document Version:** 1.0  
**Status:** Under Review  
**Classification:** Confidential - Proprietary Trading Systems & Analytics  
**Target Architecture:** StockAI Platform Stage 13 (Pattern Recognition & Alert Ingestion Layer)  

---

## 1. Executive Summary & Scope

The **StockAI Platform** integrates advanced pattern recognition engines to scan market data feeds, identify structure-based trade setups, and publish high-quality signals to the trade execution queue. High-accuracy pattern detection is vital to prevent catastrophic false-entry losses and lock in systematic edges.

This document establishes a rigorous **End-to-End (E2E) Verification Plan** to validate the automated detection, lifecycle tracking, activation thresholds, and alerting of structural chart patterns.

### 1.1 Patterns in Scope
This plan specifically targets two major families of classical technical chart structures:
1. **Head and Shoulders (Classic and Inverse)**: High-resolution multi-pivot configurations consisting of symmetrical shoulders and a higher (or lower) head.
2. **Triangle Patterns (Symmetrical, Ascending, Descending)**: Multi-point convergence structures characterized by compressing volatility and narrowing trendlines.

### 1.2 Architectural Ingestion Pipeline
The automated pattern recognition pipeline runs on a scheduled task (batch scanning) and a real-time event stream (live streaming data). It interacts with the following core modules:

```mermaid
graph TD
    A[OHLCV Ingestion Engine] -->|Store Raw Bars| B[(TimescaleDB: ohlcv_bars)]
    B -->|Fetch Sliding Window| C[Swing Pivot Detector]
    C -->|Identify High/Low Swings| D[Pattern Recognition Engine]
    D -->|detect_advanced_patterns| E[Head & Shoulders Scanner]
    D -->|detect_continuations| F[Triangle & Flag Scanner]
    E & F -->|Generate PatternEvent| G[(TimescaleDB: pattern_events)]
    G -->|Alert Dispatcher| H[Real-time WebSocket & Notification Dispatch]
    G -->|Validate Setup| I[Trading Setup Generator]
    I -->|Evaluate Checklist| J[(TimescaleDB: trading_setups)]
```

---

## 2. Granular E2E Verification Phases

---

### Phase A: Data Ingestion & Input Verification

To ensure pattern recognition is robust against data anomalies, input feeds must be verified for alignment, adjustment integrity, and consistency.

#### 1. Lookahead Bias & Sliding Window Safety
* **Objective**: Ensure that pattern detection algorithms only operate on historical and current bar index data, completely eliminating lookahead bias during backtests.
* **Verification Method**:
  * Verify that `detect_advanced_patterns` and `detect_continuations` construct moving windows strictly based on `iloc[:current_index]`.
  * Inject synthetic future bars (e.g., pricing doubling or collapsing) in the testing dataframe *after* the simulated current index. Assert that the pattern detection output remains unchanged.

#### 2. Corporate Action Adjustment Guard
* **Objective**: Confirm that price pivots are calculated using back-adjusted prices (backward-split and dividend adjustments) to prevent geometric distortion.
* **Verification Method**:
  * Input a historical 100-bar series of `AAPL` containing a 4-to-1 stock split.
  * Assert that if raw unadjusted prices are used, a false "Triangle Breakdown" is detected.
  * Execute `apply_corporate_actions.py` to backward-adjust the series, and assert that the pattern scanner correctly identifies a smooth consolidation channel with no false signals.

#### 3. Swing Pivot Consistency (No Over-Filtering)
* **Objective**: Ensure that the swing pivot detection algorithm maintains consistent sensitivity across different asset classes and timeframes (`1D`, `1H`, `15M`).
* **Verification Method**:
  * Verify the inputs passed to the detector contain both high and low pivots.
  * Confirm that swing high/low points (`swing_high`, `swing_low` in the `swings` DataFrame) do not shift chronologically when a new bar is added (pivots must be historically frozen once confirmed by the $N$-bar confirmation buffer).

---

### Phase B: Geometric & Pattern Detection Logic Validation

This phase verifies the core mathematical models of pattern construction, ensuring that shoulder symmetry, trendline slopes, and volume thresholds conform to strict mechanical definitions.

#### 1. Head & Shoulders Validation Logic
The engine scans a 5-pivot sliding window ($s_0, s_1, s_2, s_3, s_4$) to confirm:
* **Classic H&S Geometry**: High ($s_0$) $\rightarrow$ Low ($s_1$) $\rightarrow$ High ($s_2$) $\rightarrow$ Low ($s_3$) $\rightarrow$ High ($s_4$).
  * **Head Peak Check**: $\text{Head } (s_2) > \text{Left Shoulder } (s_0)$ and $\text{Head } (s_2) > \text{Right Shoulder } (s_4)$.
  * **Shoulder Symmetry**: Shoulder price levels must align within a 3% variance tolerance:
    $$\text{Shoulder Diff} = \frac{|s_0 - s_4|}{\max(s_0, s_4)} \le 0.03$$
  * **Neckline Construction**: Neckline is represented as the average of the intervening troughs:
    $$\text{Neckline} = \frac{s_1 + s_3}{2}$$
* **Inverse H&S Geometry**: Low ($s_0$) $\rightarrow$ High ($s_1$) $\rightarrow$ Low ($s_2$) $\rightarrow$ High ($s_3$) $\rightarrow$ Low ($s_4$).
  * **Head Trough Check**: $\text{Head } (s_2) < \text{Left Shoulder } (s_0)$ and $\text{Head } (s_2) < \text{Right Shoulder } (s_4)$.
  * **Symmetry Check**: Similar height check within 3% tolerance.
  * **Neckline Construction**: Average of peak 1 and peak 2:
    $$\text{Neckline} = \frac{s_1 + s_3}{2}$$

#### 2. Triangle Boundaries & Slope Validation
The engine fits regression lines (or slope vectors) on the last two swing highs and swing lows to establish boundary parameters:
* **Upper Trendline Slope ($m_{high}$)**: Slope of line passing through $h_1$ and $h_2$.
* **Lower Trendline Slope ($m_{low}$)**: Slope of line passing through $l_1$ and $l_2$.

The pattern classifications are defined by the slope convergence matrices:

| Pattern Type | Upper Slope ($m_{high}$) | Lower Slope ($m_{low}$) | Description / Geometry |
| :--- | :--- | :--- | :--- |
| **Symmetrical Triangle** | $m_{high} < -0.05$ | $m_{low} > 0.05$ | Converging boundary lines; compressing range. |
| **Ascending Triangle** | $|m_{high}| \le 0.05$ | $m_{low} > 0.05$ | Flat upper resistance ceiling, rising lower support. |
| **Descending Triangle** | $m_{high} < -0.05$ | $|m_{low}| \le 0.05$ | Falling upper resistance, flat lower support floor. |

* **Volume Confirmation Gate**: For breakout confirmation, the daily volume of the breakout bar must be at least 1.5x the 14-period Simple Moving Average of volume ($Vol \ge 1.5 \times \text{Vol\_SMA}_{14}$). Breakouts below this multiplier are flagged as invalid sideways drifts.

---

### Phase C: Pattern Lifecycle, Formation Range & Recency

The E2E test plan introduces a robust lifecycle system that tracks patterns from inception to confirmation or invalidation.

```text
               (60-80% Formed)            (Close Breaks Boundary)
 [Detected] ──────────────────> [Forming] ───────────────────────> [Confirmed]
     │                                                                 │
     │ (Price Violates Invalid Level)                                  │ (N-Bars Elapsed)
     └────────────────────────> [Invalidated] <────────────────────────┴──> [Expired]
```

#### 1. The 60–80% Formation Progress Rule
Early warning identification is critical. We define **Formation Progress** as follows:

* **Triangles**: Progress is computed based on time compression relative to the trendline intersection (apex point):
  $$\text{Apex Index} = \text{Index of Intersection of } (y = m_{high}x + C_{high}) \text{ and } (y = m_{low}x + C_{low})$$
  $$\text{Triangle Inception} = \min(\text{Index of } h_1, \text{Index of } l_1)$$
  $$\text{Formation Progress \%} = \frac{\text{Current Index} - \text{Inception}}{\text{Apex Index} - \text{Inception}} \times 100$$
  * *Verification Gate*: Trigger early warning when progress is between **60% and 80%** and the boundaries have been tested at least twice.

* **Head & Shoulders**: Comprised of a 5-pivot cycle. 
  * Progress is based on pivot completion:
    * **75-80% completion (Forming Alert Zone)**: Left Shoulder ($s_0$), Trough 1 ($s_1$), Head ($s_2$), and Trough 2 ($s_3$) are 100% complete. The price is currently rebounding and forming the Right Shoulder ($s_4$), moving towards the neckline.
  * *Verification Gate*: Assert that the status is set to `"forming"` and triggers early notification ONLY when the price approaches within 15% of the projected right shoulder price height.

#### 2. Recent Price Action & Recency Gates
* **Objective**: Filter out stale patterns that have lingered in the system without resolving, preventing trade execution on historical noise.
* **Testing Logic**:
  * Implement an expiration parameter `N_bars_recency = 5`.
  * If a pattern completes formation (e.g., right shoulder completes or triangle bounds tighten) but price fails to break out within the next $N$ bars, the pattern status must transition from `"forming"` to `"expired"`.
  * If a breakout occurs after the pattern has expired, the alert must be suppressed, and the setup marked as `"watchlist_only"` or `"rejected"`.

#### 3. Effected Values & Projection Mathematics
All detected patterns must populate the target pricing structures to allow downstream trade sizing and risk calculation:

$$\text{Projected Move (H)} = \text{Price Height from Neckline/Base to Head Peak or Base Peak}$$
* **Classic H&S Targets**:
  * $\text{Neckline Price} = \frac{s_1 + s_3}{2}$
  * $\text{Target Price} = \text{Neckline} - \text{Projected Move}$
  * $\text{Stop-Loss (Invalidation)} = \text{Head Peak } (s_2)$
* **Triangle Targets**:
  * $\text{Projected Move (H)} = \text{Price distance from } h_1 \text{ to } l_1 \text{ (Initial base height)}$
  * $\text{Bullish Breakout Target} = \text{Upper Trendline Price at Breakout} + \text{Projected Move}$
  * **Stop-Loss (Invalidation)**: The opposite trendline boundary at the breakout bar index.

---

### Phase D: Backtesting vs. Live Data Verification

Testing must validate pattern consistency when processing historical batch files versus real-time tick/streaming pipelines.

#### 1. Historical Walk-Forward Ingestion Test
* **Objective**: Verify the historical pattern-mining backtest engine does not leak future data or generate overlapping signal duplicates.
* **Verification Method**:
  * Feed a 5-year historical dataset of 10 US equities through the pattern recognition pipeline using walk-forward dates.
  * Confirm that for any specific date $T$, the database `pattern_events` record matches the offline feature-store precalculations exactly.

#### 2. Streaming Event De-Duplication Test
* **Objective**: In live operations, price streaming creates multiple tick updates inside a single bar. The system must not create multiple `pattern_events` for the same continuing pattern.
* **Verification Method**:
  * Stream 100 real-time price updates for a symbol currently forming a Symmetrical Triangle breakout.
  * Assert that the system updates the *existing* `pattern_event` row (updating `status="confirmed"`, `confirmed_at=now()`, `target_price`) instead of inserting 100 redundant rows.

#### 3. Intraday Noise & False Breakout Filters (Low Volume Zone Check)
* **Objective**: Guard against "whiplash" triggers where price briefly spikes past a boundary during thin liquidity hours, then collapses.
* **Verification Method**:
  * Feed a series where the price spikes $1\%$ above the upper triangle trendline on a low-volume bar (volume $< 0.8\text{x}$ normal SMA).
  * Assert that the pattern status remains `"forming"`, and the event is *not* transitioned to `"confirmed"`.

---

## 3. Real-Time Alert & Trigger Schema

To integrate with the messaging queue and notification dispatchers, alerts must follow a structured JSON schema depending on the pattern's lifecycle state.

### 3.1 Alert 1: Early Warning Alert (60%–80% Formation)
Fires when the pattern is geometrically validated and reaches the forming completion threshold, allowing traders/systems to prepare watchlists.

```json
{
  "alert_type": "PATTERN_EARLY_WARNING",
  "symbol": "BTCUSD",
  "timeframe": "1H",
  "pattern_id": 104829,
  "pattern_type": "Inverse Head and Shoulders",
  "pattern_family": "structural",
  "status": "forming",
  "formation_progress": "78.4%",
  "trigger_timestamp": "2026-05-08T11:15:00Z",
  "confidence": 0.98,
  "metrics": {
    "left_shoulder": 58420.00,
    "head": 56210.00,
    "right_shoulder_forming": 58390.00,
    "estimated_neckline": 59150.00,
    "symmetry_rating": "98%"
  },
  "action_required": "ADD_TO_WATCHLIST"
}
```

### 3.2 Alert 2: Pattern Activation/Breakout Alert (100% Confirmed)
Fires immediately on the breakout bar close when the price violates a boundary with high volume, triggering entry execution.

```json
{
  "alert_type": "PATTERN_ACTIVATED",
  "symbol": "BTCUSD",
  "timeframe": "1H",
  "pattern_id": 104829,
  "pattern_type": "Inverse Head and Shoulders",
  "status": "confirmed",
  "trigger_timestamp": "2026-05-08T13:00:00Z",
  "activation_price": 59180.50,
  "volume_ratio": "1.82x",
  "effected_values": {
    "entry_zone": "59180.00 - 59250.00",
    "stop_loss": 56210.00,
    "target_price": 62120.00,
    "risk_reward_ratio": 2.02,
    "projected_move_pct": "4.96%"
  },
  "action_required": "EXECUTE_ENTRY_LONG"
}
```

---

## 4. Detailed Step-by-Step E2E Test Cases

---

### Test Case 1: Classic Head & Shoulders Standard Confirmation (Long-term regime)
* **Pre-conditions**:
  * Ingested historical daily data of `AAPL` for 100 days.
  * Swing pivot points computed and stored.
* **Test Input Series**:
  * $T_0$: Left shoulder formed at \$150.00.
  * $T_1$: Trough 1 formed at \$135.00.
  * $T_2$: Head formed at \$160.00.
  * $T_3$: Trough 2 formed at \$134.00 (Neckline = \$134.50).
  * $T_4$: Right shoulder formed at \$149.00 (Symmetry difference = $0.67\%$ $\le 3\%$).
  * $T_5$: Price drops and closes at \$132.00 (Neckline broken).
* **Execution Steps**:
  1. Call `detect_advanced_patterns` with the daily series.
  2. Query database `pattern_events` table for the last entry.
* **Expected Outcome**:
  * Event detected as "Head and Shoulders".
  * Status = `"confirmed"`.
  * `neckline_price` = `134.50`.
  * `target_price` = `109.00` ($134.50 - (160.00 - 134.50)$).
  * `invalidation_price` = `160.00` (Head peak).
  * Confirmation timestamp (`confirmed_at`) set to index of $T_5$.

---

### Test Case 2: Classic Head & Shoulders Early Warning Alert (60-80% formation)
* **Pre-conditions**:
  * Troughs 1, 2, Left Shoulder, and Head are fully established. Right shoulder is in the process of forming.
* **Test Input Series**:
  * $T_0$ to $T_3$ identical to Test Case 1.
  * $T_4$: Price is rising and currently at \$148.00 (within $0.6\%$ of the left shoulder price, completing the right shoulder curve).
* **Execution Steps**:
  1. Feed series up to $T_4$ to the scanner.
* **Expected Outcome**:
  * Pattern detected with status = `"forming"`.
  * `confidence` $\approx 0.99$ (based on Left/Right shoulder height symmetry projection).
  * WebSocket alerts dispatcher publishes a `"PATTERN_EARLY_WARNING"` JSON event.
  * No entry signals are sent to the trading book (status is not `"confirmed"`).

---

### Test Case 3: Symmetrical Triangle Bullish Breakout with Volume Confirmation
* **Pre-conditions**:
  * Swing highs and lows converging. Volatility compressing.
* **Test Input Series**:
  * High Swings: $h_1 = 120.00$, $h_2 = 115.00$ ($m_{high} = -0.5$).
  * Low Swings: $l_1 = 100.00$, $l_2 = 105.00$ ($m_{low} = 0.5$).
  * Out of consolidation, the price breaks above the trendline at index $i=15$.
  * Upper trendline boundary at index 15 is projected at \$112.50.
  * Bar $i=15$ closes at \$114.00.
  * Volume on Bar 15 is 15,000 shares. The historical 14-period SMA of volume is 8,000 shares (Volume ratio = 1.875x).
* **Execution Steps**:
  1. Execute `detect_continuations` on the historical block.
* **Expected Outcome**:
  * Event detected as "Symmetrical Triangle".
  * Status = `"confirmed"`.
  * Volume ratio $> 1.5x$ verified, breakout validated.
  * `target_price` = `134.00` ($114.00 + (120.00 - 100.00)$).
  * `invalidation_price` = `112.50` (lower bound at bar 15).

---

### Test Case 4: Descending Triangle Bearish Breakdown (Volume confirmation)
* **Pre-conditions**:
  * Upper trendline falling, lower support line flat.
* **Test Input Series**:
  * High Swings: $h_1 = 80.00$, $h_2 = 75.00$ ($m_{high} = -0.4$).
  * Low Swings: $l_1 = 60.00$, $l_2 = 60.10$ ($m_{low} = 0.01$, flat support floor).
  * Boundary breakdown on Bar 20. Support level at Bar 20 is projected at \$60.20.
  * Bar 20 closes at \$58.50.
  * Volume on Bar 20 is 25,000 shares (Volume ratio = 2.1x relative to SMA of 12,000).
* **Execution Steps**:
  1. Call continuation detector on the series.
* **Expected Outcome**:
  * Event detected as "Descending Triangle".
  * Status = `"confirmed"`.
  * `neckline_price` = `60.20` (Support level).
  * `target_price` = `38.50` ($58.50 - (80.00 - 60.00)$).
  * Invalidation stop price set at Upper Trendline price on Bar 20.

---

### Test Case 5: False Breakout Filtering (Low Volume Drift)
* **Pre-conditions**:
  * Symmetrical Triangle consolidation identical to Test Case 3.
* **Test Input Series**:
  * Price breaks upper trendline ceiling of \$112.50, closing at \$113.10.
  * Volume on the breakout bar is only 6,500 shares (Volume ratio = 0.81x relative to SMA of 8,000).
* **Execution Steps**:
  1. Run continuation engine.
* **Expected Outcome**:
  * Warning logged: `"Triangle breakout invalid. Price drifted sideways without volume confirmation."`
  * No confirmation event written to database.
  * Status remains `"forming"`.

---

### Test Case 6: Neckline Retest & Pullback Handling
* **Pre-conditions**:
  * Inverse H&S is confirmed. Price has broken neckline and entered long-zone.
* **Test Input Series**:
  * Troughs and peaks established. Neckline = \$100.00.
  * Bar 1: Price closes at \$102.50 (Confirmed Breakout).
  * Bar 2: Price pulls back to \$99.50 (Retesting the broken neckline).
  * Bar 3: Price rebounds and closes at \$105.00.
* **Execution Steps**:
  1. Track the pattern event over consecutive bars.
* **Expected Outcome**:
  * On Bar 1, status updates to `"confirmed"`.
  * On Bar 2, the minor dip to \$99.50 does NOT trigger invalidation because the price remained well above the invalidation (head trough) level (\$85.00).
  * On Bar 3, target calculations remain active. The setup remains in `"validated"` or `"active"` state.

---

### Test Case 7: Low Liquidity/Zone Gap Handling
* **Pre-conditions**:
  * Extremely low volume stock (e.g., daily volume < 1000 shares) experiencing wide gaps.
* **Test Input Series**:
  * Price spikes wildly due to order book imbalance but shows no volume momentum.
* **Execution Steps**:
  1. Input illiquid ticker data.
* **Expected Outcome**:
  * Pre-execution filters in features detector flag the symbol as having `"incomplete"` or `"low_liquidity"` status.
  * Scanning is skipped for this asset, preventing corrupt pivot points from triggering system mathematical errors.

---

## 5. Automated Testing Harness (Unit Test Integration)

The testing harness is implemented in the Pytest framework. To run E2E pattern checks locally, execute:

```bash
pytest tests/unit/test_phase_23.py tests/unit/test_phase_24.py -v
```

### 5.1 Pattern Verification Assertions Matrix

| Verification File | Target Function | Key Assertions to Validate |
| :--- | :--- | :--- |
| [`test_phase_24.py`](file:///d:/Stock%20Market/tests/unit/test_phase_24.py) | `detect_advanced_patterns` | - Symmetry diff calculation $\le 3\%$<br>- Neckline calculation precision<br>- Invalidation and Target pricing equations<br>- Transition from `forming` to `confirmed` or `invalidated` |
| [`test_phase_23.py`](file:///d:/Stock%20Market/tests/unit/test_phase_23.py) | `detect_continuations` | - Upper and Lower trendline slope ranges<br>- Symmetrical, Ascending, Descending classification<br>- Volume breakout threshold gating ($\ge 1.5$x)<br>- Division-by-zero bounds during flat slopes |

---

## 6. Operational Telemetry & Monitoring

Pattern recognition system performance and health are tracked using Prometheus metrics scraped at `/metrics`.

### 6.1 Prometheus Metrics Catalog

| Metric Name | Type | Labels | Description |
| :--- | :--- | :--- | :--- |
| `pattern_detection_total` | Counter | `symbol`, `pattern_type` | Total count of patterns detected. |
| `pattern_state_transition_total` | Counter | `pattern_type`, `from_state`, `to_state` | Count of pattern lifecycle state changes. |
| `pattern_breakout_volume_ratio` | Gauge | `symbol`, `pattern_type` | Volume multiple of the confirmed breakout bar. |
| `pattern_processing_latency_seconds`| Histogram | `timeframe` | High-precision scan execution time. |
| `pattern_false_breakout_total` | Counter | `symbol` | Tracks breakouts rejected due to low volume. |

### 6.2 Grafana Real-Time Dashboard Layout
The Grafana monitoring board displays three major metric matrices:
1. **Row 1: Engine Throughput & Performance**
   * **Inference Rate**: Number of tickers processed per minute (Target: >500 tickers/min).
   * **Scan Latency**: Average computation time per chart (Target: <10ms per ticker).
2. **Row 2: Signal Quality & Validation**
   * **Breakout Success Rate**: Heatmap displaying patterns with successful target hits vs. invalidations.
   * **False Breakout Ratio**: Percentage of boundary crossings rejected due to the low-volume gate.
3. **Row 3: Active Funnel**
   * **Pattern Lifecycle Funnel**: Real-time stack of patterns in `"forming"` vs. `"confirmed"` vs. `"invalidated"` states.

---
*StockAI Platform Verification Plan. Prepared for standard operations.*
