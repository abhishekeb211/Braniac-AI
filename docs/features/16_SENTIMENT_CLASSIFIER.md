# Feature 16: LLM Sentiment & Impact Classifier (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The LLM Sentiment & Impact Classifier analyzes news headlines using a **dual-path classification system**: a fast **rule-based regex dictionary** for common patterns, with fallback to an **Ollama LLM (LLaMA3)** for complex or ambiguous headlines. The classifier outputs sentiment (`positive`, `negative`, `neutral`), event type, confidence score, impact level, and risk tags — all within a schema-constrained output format to mitigate prompt injection attacks.

---

## Architecture & Data Flow

```mermaid
graph TD
    HEADLINE[News Headline] --> RULES{Rule-Based Classifier}
    RULES -->|Match found| OUTPUT[Structured Classification]
    RULES -->|No match| LLM[Ollama LLaMA3 API]
    LLM --> SCHEMA[Schema-Constrained Output]
    SCHEMA --> OUTPUT
    OUTPUT --> DB[(news_events)]
    
    subgraph Local LLM Context
        LLM
        SCHEMA
    end
```

---

## Detailed Configuration Specifications

### Classification Taxonomies

**Event Types (`event_type`):**
- `earnings`: Quarterly/Annual results, revenue guidance
- `corporate`: Executive changes, M&A, splits, spin-offs
- `regulatory`: SEC probes, FDA approvals, rate hikes
- `macro`: Inflation, employment, geopolitical
- `other`: General PR, product announcements

**Impact Levels (`impact_level`):**
- `high`: Expected to move price > 3% (e.g., Surprise Earnings, M&A)
- `medium`: Expected to move price 1-3% (e.g., Executive resignation)
- `low`: Minimal expected price impact (e.g., Minor product update)

### FinBERT Keyword Scoring

For rule-based scoring, we utilize a local mapping inspired by FinBERT weights:
| Keyword | Sentiment | Base Impact |
|---|---|---|
| `beat(s) estimates` | Positive | 0.8 |
| `misses estimates` | Negative | 0.8 |
| `files for bankruptcy` | Negative | 1.0 |
| `announces dividend` | Positive | 0.6 |
| `investigation into` | Negative | 0.7 |

---

## Code-Level Implementation Details

### Source File: `market_ai/news/classifier.py`

```python
import json
import re
import requests
from typing import Dict, Any

class NewsClassifier:
    def __init__(self, ollama_url: str = "http://localhost:11434/api/generate"):
        self.ollama_url = ollama_url
        # Pre-compile fast regex rules
        self.rules_positive = re.compile(r'\b(beat|soar|surge|jump|record high|upgrade)\b', re.IGNORECASE)
        self.rules_negative = re.compile(r'\b(miss|plunge|crash|downgrade|lawsuit|probe)\b', re.IGNORECASE)

    def classify(self, headline: str) -> Dict[str, Any]:
        """Dual-path classification."""
        # Path 1: Fast Rule-Based Match (Sub-millisecond)
        if self.rules_positive.search(headline):
            return self._build_response("positive", "other", 0.8, "medium")
        if self.rules_negative.search(headline):
            return self._build_response("negative", "other", 0.8, "medium")

        # Path 2: LLM Fallback (200ms - 2s)
        prompt = f"""
        Analyze this financial headline. Output strictly valid JSON. Do not include markdown blocks.
        Headline: "{headline}"
        
        Required JSON Schema:
        {{
            "sentiment": "positive|negative|neutral",
            "event_type": "earnings|corporate|regulatory|macro|other",
            "confidence": 0.0 to 1.0,
            "impact_level": "high|medium|low"
        }}
        """
        try:
            resp = requests.post(self.ollama_url, json={
                "model": "llama3",
                "prompt": prompt,
                "stream": False,
                "format": "json" # Forces Ollama to output valid JSON
            }, timeout=5.0)
            
            data = resp.json()
            # Parse and validate the JSON string returned by the LLM
            llm_result = json.loads(data['response'])
            
            # Additional validation to prevent hallucinated keys
            return self._build_response(
                sentiment=llm_result.get('sentiment', 'neutral'),
                event_type=llm_result.get('event_type', 'other'),
                confidence=float(llm_result.get('confidence', 0.5)),
                impact_level=llm_result.get('impact_level', 'low')
            )
        except Exception as e:
            # Fallback if LLM is down or hallucinates bad JSON
            return self._build_response("neutral", "other", 0.1, "low")
            
    def _build_response(self, sentiment, event, conf, impact) -> dict:
        return {"sentiment": sentiment, "event_type": event, "confidence": conf, "impact_level": impact}
```

---

## API & Data Contracts

### Request: `POST /api/v1/news/classify/test` (Admin Only)

**Payload:**
```json
{
  "headline": "Tesla SEC investigation expands to Autopilot safety claims"
}
```

**Response (JSON):**
```json
{
  "classification": {
    "sentiment": "negative",
    "event_type": "regulatory",
    "confidence": 0.95,
    "impact_level": "high"
  },
  "processing_path": "llm",
  "latency_ms": 452
}
```

---

## UI / UX Design Specifications

### Sentiment Breakdown Module (`#registryView` -> Asset Detail)

Shows the aggregate sentiment for an asset over the last 7 days.

### Design Tokens

| Element | Style |
|---|---|
| **Sentiment Meter** | Semi-circle SVG. Needle points left (red), center (slate), or right (green). |
| **Keyword Bubbles**| `border-radius: 9999px; font-size: 0.8rem; padding: 4px 12px;` |

### User Interaction Flow
1. **Visual Gauge:** A speedometer-style gauge shows the aggregate sentiment score (e.g., 75% Bullish).
2. **Top Keywords:** Below the gauge, the top 5 keywords driving the sentiment are displayed as floating bubbles.
   - Example: `[Beat Estimates +0.8]` (Green Bubble)
   - Example: `[CEO Resigns -0.9]` (Red Bubble)
3. **Hover Context:** Hovering over a keyword bubble displays a tooltip listing the actual headlines that contained that phrase.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Local LLM VRAM Limits:** Running LLaMA3 locally requires ~6-8GB of VRAM. **Improvement:** If deploying on CPU-only infrastructure, replace Ollama/LLaMA3 with a quantized, task-specific distilled model like `distilroberta-finetuned-financial-news-sentiment-analysis` running via ONNX Runtime, achieving 10ms inference on CPU.
2. **Entity Resolution:** The LLM might misattribute sentiment if multiple companies are in one headline (e.g., "Apple crushes earnings while Microsoft stumbles"). **Improvement:** Implement strict Named Entity Recognition (NER) masking before classification.

### UI/UX Roadmap

1. **LLM Rationale Overlay:** Allow users to click a "Why?" button next to a sentiment tag to view the raw reasoning trace generated by the LLM (e.g., `"The model classified this as 'high' impact because 'SEC investigation' historically correlates with >5% volatility."`).
