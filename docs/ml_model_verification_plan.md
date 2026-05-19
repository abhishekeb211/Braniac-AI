# StockAI Machine Learning Model End-to-End (E2E) Verification Plan

Status: reference
Owner: ML engineering
Audience: ML engineering, QA, and governance stakeholders
Last reviewed: 2026-05-19
Document class: reference

**Document Version:** 1.0  
**Status:** Approved  
**Classification:** Confidential - Internal Research & Development  
**Target Architecture:** StockAI Platform Stage 12 (Phase 39 & Phase 40 Compliance)

---

## 1. Executive Summary & Scope

The **StockAI Platform** relies on machine learning models to rank setup watchlist candidates, generate technical-analysis signals, and identify predictive market opportunities. Given the high-stakes nature of financial data modeling, this document establishes a rigorous, end-to-end (E2E) verification plan to ensure the reliability, accuracy, safety, and operational stability of our machine learning components.

### 1.1 In-Scope ML Models
This verification plan covers the complete lifecycle of all core model families implemented in the platform:
1. **LightGBM Baseline Model (`LGBMModel`)** ([lgbm_model.py](file:///d:/Stock%20Market/market_ai/models/lgbm_model.py)): A gradient-boosting framework predicting 1d forward price direction (classification) and return magnitude (regression).
2. **CatBoost Baseline Model (`CatBoostModel`)** ([catboost_model.py](file:///d:/Stock%20Market/market_ai/models/catboost_model.py)): A gradient-boosting model natively handling categorical identifiers (exchanges, asset types) for combined directional + return regression predictions.
3. **Ensemble Predictor (`ensemble_v1`)** ([catboost_model.py#L201-L223](file:///d:/Stock%20Market/market_ai/models/catboost_model.py#L201-L223)): Consensus aggregator averaging `LGBMModel` and `CatBoostModel` probability and magnitude outputs to reduce variance.
4. **CNN-BiLSTM Deep Learning Model (`CNNBiLSTMModel`)** ([cnn_bilstm.py](file:///d:/Stock%20Market/market_ai/models/cnn_bilstm.py)): PyTorch-based neural network architecture (Conv1d → BiLSTM → Self-Attention → Dense) trained on sequence vectors of $T=60$ days of asset history.

### 1.2 Verification Taxonomy
Our testing taxonomy consists of six complementary layers of defense:

```mermaid
graph TD
    A[Raw OHLCV & Corporate Actions] -->|Validation Gates| B(A. Feature & Input Verification)
    B -->|Pipeline Safety| C(B. Offline Model Testing)
    C -->|TimeSeriesSplit / Optuna| D(C. Walk-Forward Backtesting)
    D -->|OOS Walk-Forward Gates| E(D. Real-Time Inference Check)
    E -->|FastAPI SSRF & Fallbacks| F(E. Live Feature & Model Drift)
    F -->|PSI & KL Divergence Alerts| G(F. Governance & Promotion Registry)
    G -->|Champion-Challenger Approval| H[Production Monitoring & Prometheus Scrapes]
```

---

## 2. Granular E2E Verification Phases

---

### Phase A: Feature & Input Data Validation
Before any training or inference occurs, input data must be heavily validated to prevent lookahead bias, clean garbage values, and guarantee feature-building correctness.

#### 1. Lookahead Bias Gate
* **Objective:** Ensure no future data leaks into training sets or real-time feature blocks.
* **Testing Mechanism:**
  * Assert that all targets (e.g., `_target_return`) are computed via `.shift(-1)` relative to the features.
  * Verify that feature builders (e.g., RSI, Bollinger Bands) do not use future prices.
  * Check that `TimeSeriesSplit` does not shuffle records randomly and strictly respects temporal order ($T_{train} < T_{val}$).

#### 2. Missing Value and Outlier Sanitation
* **Objective:** Gracefully handle missing indicators, extreme market spikes, and trading halts.
* **Testing Mechanism:**
  * Inject `NaN` and `Inf` into pricing bars and verify that the feature pipeline drops incomplete sequences or fills them using forward-fill/backward-fill schemas without crashing.
  * Ensure the CNN-BiLSTM normalizer (`feature_mean`, `feature_std` + `1e-8`) prevents division-by-zero errors during high-volatility halts.

#### 3. Corporate Action Adjustment Check
* **Objective:** Verify price features are split-adjusted and dividend-adjusted before feeding to tree/neural network models.
* **Testing Mechanism:**
  * Trigger `apply_corporate_actions.py` on stock symbols with pending splits.
  * Assert that historical OHLCV features are backward-adjusted and that model predictions remain continuous across the action boundaries.

---

### Phase B: Offline Model Performance Testing
This phase verifies model training mechanics, metric logging, and hyperparameter optimization stability.

#### 1. MLflow Tracking Audit
* **Objective:** Confirm all training parameters, metrics, and serialized artifacts are fully logged to MLflow and MinIO.
* **Testing Mechanism:**
  * Run a training session and assert that `mlflow.log_params()` correctly logs the Optuna parameters (e.g., `learning_rate`, `num_leaves`, `depth`).
  * Verify that metrics (Accuracy, F1, MSE) are exported to MLflow.
  * Verify that the models (`cb_classifier`, `cb_regressor`, `lgbm_classifier`, `lgbm_regressor`) are correctly saved to the MinIO artifact bucket and can be successfully reloaded.

#### 2. Optuna Hyperparameter Optimization Safety
* **Objective:** Ensure the hyperparameter search space doesn't overfit on sparse data or consume excessive computing resources.
* **Testing Mechanism:**
  * Set `n_trials=5` in pytest environments to ensure fast local verification.
  * Assert that `study.best_params` returns valid, logical parameter bounds and that validation F1 score improves or stays stable over trials.

#### 3. Ensemble Consensus Verification
* **Objective:** Validate that `ensemble_v1` predictions represent a mathematical consensus of its baseline constituents.
* **Testing Mechanism:**
  * Feed mock inputs to both LightGBM and CatBoost.
  * Assert that the ensemble probability $P_{ensemble} = \frac{P_{LGBM} + P_{CatBoost}}{2}$ and the aggregated confidence score matches the baseline variance.

---

### Phase C: Walk-Forward Validation & Backtesting
Before promotion, a model must prove its edge on out-of-sample (OOS) data across multiple market regimes.

#### 1. Out-of-Sample Date Slicing
* **Objective:** Partition date ranges into rolling train-test intervals to simulate walk-forward optimizations.
* **Testing Mechanism:**
  * Execute `generate_wf_splits(train_months=12, test_months=3)`.
  * Assert that test intervals are strictly non-overlapping with training intervals.
  * Verify that the model is trained from scratch on each historical interval before generating backtest performance statistics.

#### 2. Overfitting & Regime Collapse Detection
* **Objective:** Catch models that look excellent on training data but collapse on testing data.
* **Testing Mechanism:**
  * Calculate the **Performance Degradation Index (PDI)**:
    $$PDI = \frac{\text{Metric}_{\text{Train}} - \text{Metric}_{\text{Test}}}{\text{Metric}_{\text{Train}}}$$
  * If $PDI > 0.35$ for Accuracy/F1 or if the Out-of-Sample Sharpe/Expectancy falls negative, trigger an automatic `OverfittingWarning` flag and block promotion.

---

### Phase D: Real-Time / Inference Validation
Ensures inference reliability inside the FastAPI API router, including fallbacks when tracking servers are down.

#### 1. Batch vs. Online Feature Parity (Skew Test)
* **Objective:** Ensure that a single feature row computed in real-time matches exactly with the same row generated in a batch-training DataFrame.
* **Testing Mechanism:**
  * Assert that `feature_row[feature_names]` has zero variance compared to the database's historical `Feature` record for that specific date.

#### 2. PyTorch Sequence Framing (CNN-BiLSTM)
* **Objective:** Ensure the CNN-BiLSTM correctly frames rolling windows of size $T=60$.
* **Testing Mechanism:**
  * Mock a sliding window containing fewer than 60 days. Assert that `predict()` raises a descriptive `ValueError` instead of serving invalid output or crashing.
  * Confirm that a valid 60-day sequence produces bounded probabilities $[0, 1]$ and valid regression returns.

#### 3. High Availability (HA) Server Disconnect Fallback
* **Objective:** Ensure that if MLflow or MinIO is down, inference fallbacks use local disk-cached models instead of returning HTTP 500 errors.
* **Testing Mechanism:**
  * Mock a connection timeout on MLflow URI.
  * Trigger `/api/v1/reasoning/decision`.
  * Assert that the server logs a `WARN` event, fetches the model from the local backup directory `/market_ai/models/cache/`, and serves predictions with an HTTP 200 status.

---

### Phase E: Feature and Model Drift Detection
Detects when live market distributions deviate from training distributions, using statistical drift measurements.

#### 1. Population Stability Index (PSI) & KL Divergence Checks
* **Objective:** Monitor and flag statistical drift on active features (e.g., RSI, Volatility, Volume indicators).
* **Testing Mechanism:**
  * Compute PSI comparing 30 days of recent data (`lookback_days`) vs. 90 days of reference data (`reference_days`).
  * Verify calculation against strict limits:
    
    | PSI Value | Classification | Action Taken |
    | :--- | :--- | :--- |
    | **$< 0.10$** | **Stable** | Normal operations, no intervention. |
    | **$0.10 \le \text{PSI} \le 0.20$** | **Moderate Shift** | Log `WARN` to audit logs, notify telemetry. |
    | **$> 0.20$** | **Significant Drift** | Log `ALERT` / `CRITICAL`, trigger alert, block champion promotion. |

#### 2. Artificial Drift Injection Testing
* **Objective:** Prove that the drift engine catches real market shifts.
* **Testing Mechanism:**
  * Inject a synthetic $+5.0$ standard deviation shift into feature distributions.
  * Run the drift detector task.
  * Assert that `drift_flags` lists the shifted feature, `alert` is `True`, and a Prometheus counter increments.

---

### Phase F: Model Governance and Promotion Lifecycle
Verifies compliance with the champion-challenger process and authorization controls.

#### 1. Lifecycle State Machine Transitions
* **Objective:** Validate that transitions conform to the official security state machine.

```text
[Draft] ──> [Training] ──> [Candidate] ──> [Approved] ──> [Production] ──> [Retired / Rolled Back]
```

* **Testing Mechanism:**
  * Attempt to transition directly from `draft` to `production` bypassing `approved`. Assert that the API rejects the request with an HTTP 400.
  * Attempt promotion using a non-admin token. Assert that the RBAC shield returns an HTTP 403 Forbidden.

#### 2. Champion-Challenger Automatic Demotion Check
* **Objective:** Guarantee only one active champion model exists per asset family (`equity_us`, `equity_india`, etc.).
* **Testing Mechanism:**
  * Promote Model B (`challenger`) to champion.
  * Verify that Model A (`former champion`) is automatically marked `is_champion = False` in the database, and that the switch is audit-logged with the user ID of the admin.

---

## 3. Automated Test Suite Layout

The automated testing harness is integrated into the Pytest framework under `/tests/unit` and `/tests/integration`.

### 3.1 Unit Assertions Matrix
The following unit test scripts must be maintained and executed on every CI/CD pipeline run:

| Test File Path | Component Under Test | Target Assertions |
| :--- | :--- | :--- |
| [`test_drift_detector.py`](file:///d:/Stock%20Market/tests/unit/test_drift_detector.py) | `DriftDetector` | - Identical distributions return PSI $\approx 0.0$<br>- Shifted distributions return PSI $> 0.20$ (Alert)<br>- KL Divergence is positive and finite. |
| [`test_model_governance.py`](file:///d:/Stock%20Market/tests/unit/test_model_governance.py) | Models Router / DB | - Status updating to `candidate`<br>- Transition to `production` activates model in registry<br>- Champion promotion demotes prior champions. |
| [tests/unit/test_model_inference.py](file:///d:/Stock%20Market/tests/unit/test_model_inference.py) | LGBM, CatBoost, CNN-BiLSTM | - Output bounds: $P(\text{up}) \in [0, 1]$, return is finite<br>- Model serialization handles load/unload cleanly<br>- PyTorch model raises error on short inputs. |

### 3.2 Automated Verification Script (Mock Execution)
Below is an operational implementation of the unit test validations. This file can be run directly via `pytest` to guarantee ML component integrity.

```python
# Save as tests/unit/test_model_inference.py
import pytest
import numpy as np
import pandas as pd
from unittest.mock import MagicMock, patch
from market_ai.models.catboost_model import CatBoostModel, ensemble_predict
from market_ai.models.lgbm_model import LGBMModel

@pytest.fixture
def sample_feature_df():
    # Construct synthetic features for US equities
    np.random.seed(42)
    rows = 100
    df = pd.DataFrame({
        "close": np.random.uniform(100, 150, rows),
        "return_1d": np.random.normal(0.001, 0.02, rows),
        "rsi_14": np.random.uniform(20, 80, rows),
        "macd_line": np.random.normal(0, 1.5, rows),
        "sma_50": np.random.uniform(98, 148, rows),
    })
    return df

def test_lgbm_model_initialization():
    """Verify LightGBM model initializes and handles requirements checks."""
    try:
        model = LGBMModel(asset_type="equity_us")
        assert model.MODEL_FAMILY == "lgbm"
        assert model.clf is None
        assert model.reg is None
    except ImportError:
        pytest.skip("lightgbm package not installed in current environment")

def test_catboost_model_initialization():
    """Verify CatBoost model initializes and handles requirements checks."""
    try:
        model = CatBoostModel(asset_type="equity_us")
        assert model.MODEL_FAMILY == "catboost"
        assert model.clf is None
        assert model.reg is None
    except ImportError:
        pytest.skip("catboost package not installed in current environment")

def test_ensemble_consensus_math():
    """Verify that ensemble average matches its constituent mathematics exactly."""
    lgbm_pred = {"direction_prob": 0.80, "predicted_return": 0.04, "confidence": 0.60}
    catboost_pred = {"direction_prob": 0.60, "predicted_return": 0.02, "confidence": 0.20}
    
    ensemble = ensemble_predict(lgbm_pred, catboost_pred)
    
    assert ensemble["model_name"] == "ensemble_v1"
    assert ensemble["direction_prob"] == 0.70  # (0.80 + 0.60) / 2
    assert ensemble["predicted_return"] == 0.03  # (0.04 + 0.02) / 2
    assert pytest.approx(ensemble["confidence"]) == 0.40  # abs(0.70 - 0.5) * 2
```

---

## 4. Operational Monitoring & Live Verification

Once models are deployed, they are continuously verified using runtime metrics and alerts.

### 4.1 Prometheus Metrics Schema
The system exposes the following metrics at `/metrics` to track ML operational health in real-time:

| Metric Name | Type | Labels | Description |
| :--- | :--- | :--- | :--- |
| `model_inference_count` | Counter | `model_name`, `symbol` | Cumulative volume of model predictions served. |
| `model_inference_latency_seconds` | Histogram | `model_name` | Latency distribution of forward passes. |
| `model_drift_psi_score` | Gauge | `asset_id`, `feature_name` | Current Population Stability Index score. |
| `model_governance_promotion_total` | Counter | `model_name`, `operator` | Track count of model promotions. |
| `model_fallback_execution_total` | Counter | `model_family` | Total triggers of local-cache fallback on MLflow timeout. |

### 4.2 Grafana Telemetry Dashboard Layout
A standard monitoring dashboard is configured with three rows:
1. **Row 1: Operational Health**
   * Left: Inference Latency (ms) (Target $<50$ms for trees, $<150$ms for PyTorch deep learning models).
   * Right: Fallback Execution Events (Target: 0).
2. **Row 2: Model Performance & Drift**
   * Left: Feature Drift (PSI) Heatmap over common symbols (High-contrast yellow/red highlights for symbols with $PSI > 0.1$ and $PSI > 0.2$).
   * Right: Backtest vs. Live Sharpe ratio divergence graphs.
3. **Row 3: Audit Trail**
   * Unified list of recent model promotions, rollbacks, and database schema migrations.

---

## 5. DR & Recovery Playbooks

> [!WARNING]
> **HIGH-RISK SCENARIO:** A deployed model displays performance degradation or high drift, leading to inaccurate signals or system crashes.

### 5.1 Manual Rollback Execution
To immediately evict an unstable production model and reinstate the previous verified champion, execute the rollback API trigger:

```bash
# Authenticate and run the manual rollback script
curl -X POST http://localhost:8000/api/v1/models/ensemble_v1_equity_us/rollback \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"comments": "Emergency rollback due to high feature drift PSI=0.28"}'
```

### 5.2 Verification of Rollback Success
After running the rollback, verify the state by asserting:
1. The `audit_logs` table contains a record with `event_type="model_rollback"` and the admin operator username.
2. The endpoint `/api/v1/system/health/deep` returns `"healthy"`.
3. Clear cache and run a single reasoning request:
   ```bash
   curl -X POST http://localhost:8000/api/v1/reasoning/decision \
     -H "Authorization: Bearer $USER_TOKEN" \
     -d '{"symbol": "AAPL", "model_name": "ensemble_v1"}'
   ```
   Confirm that the response contains valid outputs and uses the rolled-back baseline model.

---

*StockAI Platform Verification Plan. Prepared for standard operations.*
