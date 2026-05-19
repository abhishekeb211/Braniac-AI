# Feature 21: Daily Intelligence Reports (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Daily Intelligence Reports engine generates automated, comprehensive market summaries. These reports synthesize the day's backfill ingestion, newly detected technical setups, major news events, and portfolio performance into highly readable Markdown, PDF, and JSON formats. Reports can be scheduled for delivery or downloaded on demand.

---

## Architecture & Data Flow

```mermaid
graph TD
    SCHEDULE[Celery Beat Schedule] --> GEN[Report Generator]
    API[User On-Demand Request] --> GEN
    
    DB_SIG[(signals)] --> GEN
    DB_NEWS[(news_events)] --> GEN
    DB_PORT[(paper_trades_ledger)] --> GEN
    DB_BT[(backtest_runs)] --> GEN
    
    GEN --> MD[Markdown Formatter]
    GEN --> PDF[PDF Renderer]
    
    MD --> STORE[(MinIO /reports)]
    PDF --> STORE
    
    STORE --> DASH[Frontend Reports View]
    STORE --> EMAIL[Email / Telegram Dispatch]
```

---

## Detailed Configuration Specifications

### Report Template Structure (Markdown)

The report generator utilizes Jinja2 templates to compile data.

```markdown
# StockAI Daily Intelligence: {{ date }}

## Market Overview
- Total Signals Generated: {{ metrics.signals_total }}
- Top Sector Momentum: {{ metrics.top_sector }}

## High-Conviction Setups (5-Star & Above)
{% for setup in top_setups %}
### {{ setup.symbol }} - {{ setup.direction | upper }}
- **Reason:** {{ setup.trigger_reason }}
- **Entry:** {{ setup.entry }} | **Target:** {{ setup.target }} | **RRR:** {{ setup.rrr }}
- **Confidence:** {{ setup.confidence * 100 }}%
{% endfor %}

## Event Risk Matrix
{% for event in high_impact_news %}
- **{{ event.symbol }}**: {{ event.headline }} (Sentiment: {{ event.sentiment }})
{% endfor %}
```

---

## Code-Level Implementation Details

### Source File: `market_ai/reporting/generator.py`

```python
import markdown
from weasyprint import HTML
import boto3
from datetime import datetime

class ReportGenerator:
    def __init__(self, db_session, minio_client):
        self.db = db_session
        self.s3 = minio_client

    def render_pdf(self, markdown_text: str, filename: str) -> str:
        """
        Converts Markdown to PDF using python-markdown and WeasyPrint,
        applying custom CSS for professional financial styling.
        """
        # 1. Convert MD to HTML
        html_content = markdown.markdown(markdown_text, extensions=['tables', 'fenced_code'])
        
        # 2. Inject CSS for print styling
        css = """
        <style>
            body { font-family: 'Inter', sans-serif; color: #333; line-height: 1.6; }
            h1 { color: #1e293b; border-bottom: 2px solid #3b82f6; padding-bottom: 10px; }
            table { width: 100%; border-collapse: collapse; margin-bottom: 20px; }
            th, td { border: 1px solid #e2e8f0; padding: 12px; text-align: left; }
            th { background-color: #f8fafc; }
            .disclaimer { font-size: 0.8rem; color: #64748b; text-align: center; margin-top: 50px; }
        </style>
        """
        full_html = f"<!DOCTYPE html><html><head>{css}</head><body>{html_content}<div class='disclaimer'>For Research Purposes Only - Not Financial Advice</div></body></html>"
        
        # 3. Render PDF to memory
        pdf_bytes = HTML(string=full_html).write_pdf()
        
        # 4. Upload to MinIO
        s3_path = f"reports/pdf/{filename}"
        self.s3.put_object(
            Bucket='stockai-artifacts',
            Key=s3_path,
            Body=pdf_bytes,
            ContentType='application/pdf'
        )
        return s3_path
```

---

## API & Data Contracts

### Request: `POST /api/v1/reports/generate` (Admin Only)

**Payload:**
```json
{
  "report_type": "daily",
  "target_date": "2026-05-12",
  "include_crypto": false
}
```

**Response (JSON):**
```json
{
  "status": "success",
  "report_id": 412,
  "download_urls": {
    "markdown": "http://localhost:9001/stockai-artifacts/reports/md/daily_2026-05-12.md",
    "pdf": "http://localhost:9001/stockai-artifacts/reports/pdf/daily_2026-05-12.pdf"
  }
}
```

---

## UI / UX Design Specifications

### Intelligence Reports Archive (`#reportsView`)

### Design Tokens

| Element | Style |
|---|---|
| **PDF Icon** | `color: #ef4444; font-size: 1.5rem;` |
| **MD Icon** | `color: #3b82f6; font-size: 1.5rem;` |
| **Report Card** | `background: rgba(30, 41, 59, 0.5); transition: transform 0.2s` |

### User Interaction Flow
1. **Gallery View:** Reports are displayed as a masonry grid of cards, sorted by newest first.
2. **Inline Reading:** Clicking a report card expands an inline Markdown viewer. The text is rendered via `marked.js` and styled with GitHub-flavored markdown CSS rules (`.markdown-body`).
3. **Downloading:** A sticky action bar at the top of the viewer contains a "Download PDF" button. Clicking it hits the MinIO presigned URL, triggering a browser download (`download` attribute).

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **PDF Generation Blocking:** Generating a 15-page PDF via WeasyPrint can take 3-5 seconds and uses heavy CPU. **Improvement:** Move the `render_pdf` call exclusively to a dedicated Celery queue (`celery -A services.worker.celery_app worker -Q rendering`) so it doesn't block data ingestion workers.

### UI/UX Roadmap

1. **Report Subscriptions:** Add a UI module where users can input their email address and select specific report types to receive automatically via an SMTP integration (e.g., SendGrid) at 8:00 AM local time daily.
