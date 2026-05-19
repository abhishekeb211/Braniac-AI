# Feature 19: ML Model Lifecycle & Governance (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The ML Model Lifecycle & Governance system manages the full lifecycle of machine learning models — from training through production deployment and retirement. It uses **MLflow** for experiment tracking, **Optuna** for hyperparameter optimization, **PSI-based drift detection**, and a strict **champion-challenger governance model** requiring human approval before production promotion. The platform supports 12 architectures including **LightGBM**, **CNN-BiLSTM**, and **Temporal Fusion Transformers (TFT)**.

---

## Architecture & Data Flow

```mermaid
graph TD
    DATA[(Feature Store)] --> TRAIN[Model Training]
    TRAIN -->|Optuna HPO| MLFLOW[(MLflow Tracking)]
    MLFLOW --> CAND[Candidate Model]
    CAND --> DRIFT[Drift Detector PSI]
    DRIFT -->|PSI < 0.10| STABLE[Stable]
    DRIFT -->|PSI > 0.20| ALERT[Drift Alert]
    CAND --> APPROVE{Human Approval}
    APPROVE -->|Approved| PROD[Production Champion]
    APPROVE -->|Rejected| REJECT[Rejected]
    PROD --> INFER[Inference API]
    PROD --> ROLLBACK[Rollback if Issues]
```

---

## Detailed Configuration Specifications

### Hyperparameter Optimization (Optuna Search Spaces)

| Model | Hyperparameter | Search Range | Type |
|---|---|---|---|
| LightGBM | `num_leaves` | 20 - 150 | Integer |
| LightGBM | `learning_rate`| 0.01 - 0.2 | Float (log) |
| CNN-BiLSTM | `dropout_rate` | 0.1 - 0.5 | Float |
| CNN-BiLSTM | `lstm_units` | 32, 64, 128 | Categorical |

### Drift Detection (Population Stability Index)

The PSI metric detects if the distribution of a feature today differs significantly from the distribution when the model was trained.

| PSI Score | Meaning | Action Triggered |
|---|---|---|
| **< 0.10** | Stable | None |
| **0.10 - 0.20** | Moderate Shift | Log Warning |
| **> 0.20** | Significant Drift | Block promotion, trigger alert |

---

## Code-Level Implementation Details

### Source File: `market_ai/monitoring/drift.py`

```python
import numpy as np
import pandas as pd

def calculate_psi(expected: pd.Series, actual: pd.Series, buckets: int = 10) -> float:
    """
    Calculates Population Stability Index to detect feature drift.
    """
    # Create bin edges based on the expected (training) data distribution
    breakpoints = np.arange(0, buckets + 1) / (buckets) * 100
    bins = np.percentile(expected, breakpoints)
    
    # Handle duplicate bin edges (can happen if data is highly skewed/0-heavy)
    bins = np.unique(bins)
    
    # Calculate frequencies in each bucket
    expected_percents = np.histogram(expected, bins)[0] / len(expected)
    actual_percents = np.histogram(actual, bins)[0] / len(actual)
    
    # Replace 0 with tiny epsilon to prevent division by zero or log(0)
    expected_percents = np.where(expected_percents == 0, 0.0001, expected_percents)
    actual_percents = np.where(actual_percents == 0, 0.0001, actual_percents)
    
    # PSI Formula: sum((Actual% - Expected%) * ln(Actual% / Expected%))
    psi_value = np.sum((actual_percents - expected_percents) * np.log(actual_percents / expected_percents))
    
    return float(psi_value)
```

### Source File: `services/api/routers/governance.py`

```python
@router.post("/{model_id}/promote")
async def promote_model(model_id: str, db: AsyncSession, current_user = Depends(require_role(["admin"]))):
    """
    Champion-Challenger Promotion Logic. Only Admins can execute.
    """
    # 1. Fetch model
    candidate = await get_model_run(db, model_id)
    if candidate.status != "candidate":
        raise HTTPException(400, "Only 'candidate' models can be promoted.")
        
    # 2. Check drift blocks
    if candidate.max_psi_score > 0.20:
        raise HTTPException(400, "Cannot promote: Significant feature drift detected (>0.20 PSI).")
        
    # 3. Demote current champion
    await demote_current_champion(db, asset_type=candidate.asset_type)
    
    # 4. Promote candidate
    candidate.status = "production"
    candidate.is_champion = True
    candidate.promoted_by = current_user.username
    candidate.promoted_at = datetime.utcnow()
    
    # 5. Log audit trail
    await log_audit_event(db, action="MODEL_PROMOTION", user=current_user.username, details=f"Promoted {model_id} to Champion.")
    
    await db.commit()
    return {"status": "success", "message": f"{model_id} is now in production."}
```

---

## API & Data Contracts

### Request: `GET /api/v1/models/status/US_EQ`

**Response Payload (JSON):**
```json
{
  "asset_class": "US_EQ",
  "champion": {
    "model_id": "lgbm_v4_891",
    "architecture": "LightGBM",
    "accuracy": 0.58,
    "promoted_by": "admin_user",
    "running_since": "2026-04-15T00:00:00Z"
  },
  "challengers": [
    {
      "model_id": "cnn_bilstm_v1_004",
      "status": "candidate",
      "accuracy": 0.61,
      "max_drift_psi": 0.05
    }
  ]
}
```

---

## UI / UX Design Specifications

### AI Models Governance Dashboard (`#modelsView`)

This view allows Admins to review and approve models.

### Design Tokens

| Element | Style |
|---|---|
| **Champion Crown Icon**| `color: #eab308; font-size: 1.2rem;` (Gold) |
| **PSI Safe Bar** | `background: #10b981; width: 5%` (Green, small fill) |
| **PSI Danger Bar** | `background: #ef4444; width: 25%` (Red, large fill) |
| **Action Button** | `background: transparent; border: 1px solid #3b82f6; color: #3b82f6; border-radius: 4px` |

### User Interaction Flow
1. **Comparison View:** The UI shows the Current Champion on the left and the Top Challenger on the right. Key metrics (Accuracy, F1, Max Drawdown) are displayed side-by-side with green/red arrows indicating whether the Challenger is better or worse.
2. **Drift Warning:** If the Challenger has PSI > 0.20, the "Promote to Production" button is strictly `disabled`. A red warning text explains why.
3. **Approval Modal:** If the Admin clicks "Promote", a confirmation modal appears requiring them to type the word "PROMOTE" to prevent accidental clicks, emphasizing the severity of swapping a live trading model.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Cold Start Latency:** When a new Champion is promoted, the FastAPI workers must load the `.pkl` or `.pt` model file from disk into RAM. For large PyTorch models, this causes a 2-5 second latency spike on the first prediction. **Improvement:** Implement a Model Warm-up hook that loads the new model into memory in a background thread *before* swapping the inference pointer.
2. **ONNX Export:** **Improvement:** Standardize all model outputs (Sklearn, LightGBM, PyTorch) by exporting them to ONNX format. This allows the Inference API to use a single, highly optimized C++ ONNX Runtime engine rather than maintaining distinct prediction logic for 12 different frameworks.
