# Feature 18: Explainable Signal Builder (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Explainable Signal Builder generates **fully transparent research signals** where every signal includes a complete evidence trail explaining why it was generated. Signals include trigger reason, trend evidence, indicator evidence, pattern evidence, setup evidence, news evidence, backtest evidence, entry/SL/targets, confidence score, and data quality state. A signal is generated **only** when all mandatory conditions pass — otherwise it is rejected with a specific reason.

---

## Architecture & Data Flow

```mermaid
graph TD
    FUSION[Composite Score] --> BUILDER[Signal Builder]
    SETUP[(trading_setups)] --> BUILDER
    NEWS[(news_events)] --> BUILDER
    BACKTEST[(backtest_runs)] --> BUILDER
    INDICATORS[(technical_indicators)] --> BUILDER
    BUILDER --> REJECT{Rejection Rules}
    REJECT -->|9 rejection checks pass| SIGNAL[Signal Generated]
    REJECT -->|Any check fails| BLOCKED[Signal Rejected]
    SIGNAL --> DB[(signals)]
    SIGNAL --> AUDIT[(audit_logs)]
    SIGNAL --> NOTIFY[Notification Dispatcher]
```

---

## Detailed Configuration Specifications

### The 9 Signal Rejection Rules

This is the ultimate gatekeeper. Even if a setup has a 100% win rate in backtesting, it will be blocked here if current conditions are unsafe.

| Rule # | Rejection Condition | Log Output Example |
|---|---|---|
| 1 | `entry`, `stop_loss`, or `target` is None | `"Rejected: Incomplete trade geometry."` |
| 2 | `risk_reward_ratio < 1.0` | `"Rejected: RRR (0.8) fails minimum threshold."` |
| 3 | `data_quality == 'failed'` | `"Rejected: Data quality critical failure."` |
| 4 | News Tier == 4 AND Sentiment is Opposed | `"Rejected: Contradictory social media rumor."` |
| 5 | Setup Backtest Win Rate < 40% | `"Rejected: Historical backtest evidence too weak."` |
| 6 | Pattern status is `forming` | `"Rejected: Pattern breakout unconfirmed."` |
| 7 | `corporate_action == 'adjustment_pending'` | `"Rejected: Pending corporate action."` |
| 8 | Conflicting Active Signal exists | `"Rejected: Active SHORT signal already exists for asset."` |
| 9 | `confidence_score < 0.60` | `"Rejected: Fusion score (0.55) below confidence threshold."` |

---

## Code-Level Implementation Details

### Source File: `market_ai/signals/signal_builder.py`

```python
import json
from datetime import datetime
from typing import Dict, Any, Tuple

class SignalBuilder:
    def __init__(self, db_session):
        self.db = db_session

    def _build_trigger_reason(self, setup: Dict, tech: Dict, news: Dict) -> str:
        """
        Constructs a human-readable, grammatically correct explanation using string templating.
        """
        direction_text = "Bullish" if setup['direction'] == "long" else "Bearish"
        
        reason = f"{setup['setup_name']} ({direction_text}) detected."
        
        # Append technical evidence
        if tech.get('volume_expansion'):
            reason += f" Confirmed by high volume breakout."
        if tech.get('rsi_zone') in ('oversold', 'overbought'):
            reason += f" RSI indicates {tech['rsi_zone']} conditions ({tech['rsi_14']:.1f})."
            
        # Append news evidence
        if news.get('headline'):
            reason += f" Supported by recent {news['event_type']} news: '{news['headline']}'."
            
        return reason

    def attempt_signal_generation(self, asset: str, data: Dict) -> Tuple[bool, str, Dict]:
        """Runs rejection rules and builds the final signal object."""
        # Check Rules
        if data['setup']['risk_reward_ratio'] < 1.0:
            return False, "Rejected Rule 2: Low RRR", {}
            
        if data['quality']['status'] == 'failed':
            return False, "Rejected Rule 3: Data Quality Failure", {}
            
        # If passed, build object
        signal_record = {
            "internal_symbol": asset,
            "direction": data['setup']['direction'],
            "trigger_reason": self._build_trigger_reason(data['setup'], data['tech'], data['news']),
            "confidence": data['fusion_score'],
            "entry_price": data['setup']['entry'],
            "stop_loss": data['setup']['stop_loss'],
            "target_1": data['setup']['target_1'],
            "evidence_blob": json.dumps(data) # Store entire state snapshot for audit
        }
        
        return True, "Signal Generated", signal_record
```

---

## API & Data Contracts

### Request: `GET /api/v1/audit/signals/latest`

**Response Payload (JSON):**
```json
{
  "signal_id": 8841,
  "symbol": "US_EQ_NVDA",
  "direction": "long",
  "trigger_reason": "Flag and Pole Breakout (Bullish) detected. Confirmed by high volume breakout. Supported by recent earnings news: 'NVDA crushes Q3 estimates'.",
  "entry_price": 850.50,
  "stop_loss": 810.00,
  "target_1": 930.00,
  "confidence": 0.88,
  "status": "active",
  "created_at": "2026-05-12T14:30:00Z"
}
```

---

## UI / UX Design Specifications

### AI Alerts Ledger (`#alertsView`)

The main feed where users consume generated signals.

### Design Tokens

| Element | Style |
|---|---|
| **Signal Row Container** | `border-left: 4px solid var(--bullish-green)` (Dynamic based on direction) |
| **Trigger Reason Text**| `font-size: 0.95rem; line-height: 1.5; color: #cbd5e1` (Readable body text) |
| **Evidence JSON Viewer**| `background: #0f172a; border-radius: 6px; padding: 12px; font-family: monospace` |

### User Interaction Flow
1. **Real-time Arrival:** A new signal flashes briefly (`animation: highlightFade 2s`) as it prepends to the top of the ledger.
2. **Reading the Rationale:** The `trigger_reason` is prominently displayed. If the text is long, it is clamped to 2 lines with a "Read More" expansion toggle.
3. **Audit Trail Inspection:** A small `[ {} View Raw Evidence ]` button allows technical users to open a modal displaying the raw `evidence_blob` JSON, proving exactly what data the system saw at the millisecond the signal was generated.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Database Blob Storage:** Storing the entire `evidence_blob` JSON in the PostgreSQL `signals` table will cause the database size to balloon quickly. **Improvement:** Write the `evidence_blob` to an object in MinIO (e.g., `s3://stockai-artifacts/evidence/signal_8841.json`) and only store the S3 path in the relational database.

### UI/UX Roadmap

1. **LLM Signal Summarization:** Instead of the string-templated `_build_trigger_reason`, pass the raw evidence JSON to the local LLaMA3 model and ask it to write a 2-sentence "Analyst Summary" of the trade in natural, conversational English, creating a much more human-like user experience.
