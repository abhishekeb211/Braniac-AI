"""
Generate StockAI Project Report as a formatted .docx document.

Typography contract
-------------------
  Body text        : Times New Roman, 12 pt, justified
  Heading 1 (ch.)  : Times New Roman, 16 pt, bold + blue underline rule
  Heading 2 (sec.) : Times New Roman, 14 pt, bold
  Heading 3 (sub.) : Times New Roman, 12 pt, bold
  Table header     : Times New Roman, 11 pt, bold, white on blue #4F81BD
  Table body       : Times New Roman, 11 pt, alternating row fill
  Cover title      : 36 pt bold, brand blue #1F497D
  Disclaimer       : 10 pt italic grey
  Margins          : L 3.0 cm / R 2.5 cm / T 2.5 cm / B 2.5 cm

Output
------
  reports/StockAI_Project_Report_20260519.docx

Usage
-----
  python scripts/generate_project_report_docx.py
"""
from __future__ import annotations

import subprocess
import sys
from datetime import datetime


def _ensure_docx() -> None:
    """Auto-install python-docx if not already available."""
    try:
        import docx  # noqa: F401
    except ImportError:
        print("[setup] python-docx not found — installing now …")
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "python-docx>=1.1.0"],
            stdout=subprocess.DEVNULL,
        )
        print("[setup] python-docx installed.")


_ensure_docx()

# ── imports (after optional install) ─────────────────────────────────────────
from pathlib import Path  # noqa: E402

from docx import Document  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Inches, Pt, RGBColor  # noqa: E402

# ── constants ─────────────────────────────────────────────────────────────────
FONT = "Times New Roman"
BODY_PT = Pt(12)
H1_PT = Pt(16)
H2_PT = Pt(14)
H3_PT = Pt(12)
TBL_PT = Pt(11)
BLUE_HEADER = "4F81BD"
BLUE_DARK = RGBColor(0x1F, 0x49, 0x7D)
BLUE_MID = RGBColor(0x4F, 0x81, 0xBD)
GREY = RGBColor(0x80, 0x80, 0x80)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
ROW_ALT = "DCE6F1"
ROW_WHITE = "FFFFFF"


# ══════════════════════════════════════════════════════════════════════════════
# Low-level helpers
# ══════════════════════════════════════════════════════════════════════════════

def _font(run, size: Pt, bold: bool = False, italic: bool = False,
          color: RGBColor | None = None) -> None:
    run.font.name = FONT
    run.font.size = size
    run.font.bold = bold
    run.font.italic = italic
    if color:
        run.font.color.rgb = color
    # Ensure East-Asian font matches
    rPr = run._element.get_or_add_rPr()
    rPr.get_or_add_rFonts().set(qn("w:eastAsia"), FONT)


def _underline_paragraph(para) -> None:
    """Adds a single blue bottom border to a paragraph (used below H1)."""
    pPr = para._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bot = OxmlElement("w:bottom")
    bot.set(qn("w:val"), "single")
    bot.set(qn("w:sz"), "6")
    bot.set(qn("w:space"), "1")
    bot.set(qn("w:color"), BLUE_HEADER)
    pBdr.append(bot)
    pPr.append(pBdr)


def _cell_shade(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)


# ══════════════════════════════════════════════════════════════════════════════
# Document-level helpers
# ══════════════════════════════════════════════════════════════════════════════

def _set_margins(doc: Document) -> None:
    for sec in doc.sections:
        sec.top_margin = Cm(2.5)
        sec.bottom_margin = Cm(2.5)
        sec.left_margin = Cm(3.0)
        sec.right_margin = Cm(2.5)


def _page_break(doc: Document) -> None:
    doc.add_page_break()


def _body(doc: Document, text: str,
          before: Pt = Pt(0), after: Pt = Pt(6)) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = before
    p.paragraph_format.space_after = after
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    _font(p.add_run(text), BODY_PT)


def _h1(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(6)
    _font(p.add_run(text), H1_PT, bold=True)
    _underline_paragraph(p)


def _h2(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    _font(p.add_run(text), H2_PT, bold=True)


def _h3(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    _font(p.add_run(text), H3_PT, bold=True)


def _bullet(doc: Document, text: str, level: int = 0) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.left_indent = Inches(0.25 + level * 0.25)
    p.paragraph_format.space_after = Pt(3)
    _font(p.add_run(text), BODY_PT)


def _numbered(doc: Document, text: str) -> None:
    p = doc.add_paragraph(style="List Number")
    p.paragraph_format.left_indent = Inches(0.25)
    p.paragraph_format.space_after = Pt(3)
    _font(p.add_run(text), BODY_PT)


def _table(doc: Document, headers: list[str],
           rows: list[list[str]]) -> None:
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.LEFT

    # Header row
    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        cell.paragraphs[0].clear()
        run = cell.paragraphs[0].add_run(h)
        _font(run, TBL_PT, bold=True, color=WHITE)
        _cell_shade(cell, BLUE_HEADER)

    # Data rows
    for r_idx, row_data in enumerate(rows):
        fill = ROW_ALT if r_idx % 2 == 0 else ROW_WHITE
        for c_idx, text in enumerate(row_data):
            cell = tbl.rows[r_idx + 1].cells[c_idx]
            cell.paragraphs[0].clear()
            _font(cell.paragraphs[0].add_run(str(text)), TBL_PT)
            _cell_shade(cell, fill)

    doc.add_paragraph()


def _image(doc: Document, rel_path: str, caption: str,
           width: float = 6.3) -> None:
    """Add a centered screenshot with a compact caption."""
    image_path = Path(__file__).parent.parent / rel_path
    if not image_path.exists():
        _body(doc, f"Evidence image unavailable: {rel_path}")
        return

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.add_picture(str(image_path), width=Inches(width))

    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = cap.add_run(f"{caption} Source: {rel_path}")
    _font(r, Pt(9), italic=True, color=GREY)


def _toc_line(doc: Document, num: str, title: str,
              sub: bool = False) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    if sub:
        p.paragraph_format.left_indent = Inches(0.4)
    r1 = p.add_run(f"{num}  ")
    _font(r1, BODY_PT, bold=True)
    r2 = p.add_run(title)
    _font(r2, BODY_PT)


def _field(doc: Document, label: str, value: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    _font(p.add_run(f"{label}: "), BODY_PT, bold=True)
    _font(p.add_run(value), BODY_PT)


# ══════════════════════════════════════════════════════════════════════════════
# Cover page
# ══════════════════════════════════════════════════════════════════════════════

def _cover(doc: Document) -> None:
    for _ in range(3):
        doc.add_paragraph()

    # Main title
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("StockAI")
    r.font.name = FONT
    r.font.size = Pt(36)
    r.font.bold = True
    r.font.color.rgb = BLUE_DARK

    # Subtitle
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p2.add_run("Internal Market Research Platform")
    r2.font.name = FONT
    r2.font.size = Pt(18)
    r2.font.color.rgb = BLUE_MID

    doc.add_paragraph()

    # Report label
    p3 = doc.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r3 = p3.add_run("ENTERPRISE PROJECT REPORT")
    r3.font.name = FONT
    r3.font.size = Pt(20)
    r3.font.bold = True

    doc.add_paragraph()
    doc.add_paragraph()

    # Metadata block
    meta = [
        ("Report Date", "19 May 2026"),
        ("Classification", "Internal — Not for Public Distribution"),
        ("Audience", "Engineering Leadership, Platform Operations, Product Governance"),
        ("Scope", "Internal Market Research Platform  —  Sandbox Mode"),
        ("Prepared By", "Platform Engineering Team"),
        ("Version", "1.0"),
    ]
    for label, value in meta:
        mp = doc.add_paragraph()
        mp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_l = mp.add_run(f"{label}: ")
        r_l.font.name = FONT
        r_l.font.size = Pt(12)
        r_l.font.bold = True
        r_v = mp.add_run(value)
        r_v.font.name = FONT
        r_v.font.size = Pt(12)

    doc.add_paragraph()
    doc.add_paragraph()

    # Disclaimer
    dp = doc.add_paragraph()
    dp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_d = dp.add_run(
        "StockAI does not guarantee profits. It does not provide personalized investment advice.\n"
        "It does not execute live trades. All outputs are research signals intended for human review only."
    )
    r_d.font.name = FONT
    r_d.font.size = Pt(10)
    r_d.font.italic = True
    r_d.font.color.rgb = GREY


# ══════════════════════════════════════════════════════════════════════════════
# Table of contents
# ══════════════════════════════════════════════════════════════════════════════

def _toc(doc: Document) -> None:
    _page_break(doc)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _font(p.add_run("TABLE OF CONTENTS"), H1_PT, bold=True)
    doc.add_paragraph()

    entries = [
        ("1", "Executive Summary", False),
        ("1.1", "What the Project Is", True),
        ("1.2", "Why the Project Exists", True),
        ("1.3", "Architecture-First Design Principles", True),
        ("1.4", "Key Metrics at a Glance", True),
        ("2", "Platform Overview and Product Boundary", False),
        ("2.1", "Product Boundary and Non-Goals", True),
        ("2.2", "Core User Workflow Model", True),
        ("2.3", "Safety Guardrails", True),
        ("3", "System Architecture", False),
        ("3.1", "End-to-End Data and Signal Lifecycle", True),
        ("3.2", "Runtime Container Stack", True),
        ("3.3", "API Surface", True),
        ("3.4", "Core Module Layers", True),
        ("3.5", "Data and Storage Design", True),
        ("3.6", "Background Processing and Pipeline", True),
        ("3.7", "Visual Evidence and Service Entry Points", True),
        ("4", "Implementation Status", False),
        ("4.1", "Completed Phases (1–15)", True),
        ("4.2", "Feature Coverage Summary", True),
        ("4.3", "User-Facing Evidence Views", True),
        ("5", "Operational Health and Audit", False),
        ("5.1", "Audit Snapshot (May 2026)", True),
        ("5.2", "Latency Benchmark", True),
        ("5.3", "Quality and Governance Gates", True),
        ("6", "Security and Safety Posture", False),
        ("6.1", "Safety Guards", True),
        ("6.2", "Authentication and RBAC", True),
        ("6.3", "Network Segregation", True),
        ("6.4", "Governance and Release-Gate Integration", True),
        ("7", "Data Ingestion and Coverage", False),
        ("7.1", "Ingestion Schedule", True),
        ("7.2", "Data Sources", True),
        ("8", "Machine Learning and Model Governance", False),
        ("8.1", "Model Families", True),
        ("8.2", "Retraining Pipeline", True),
        ("9", "Enterprise Documentation, Frontend, and Reporting", False),
        ("9.1", "Documentation Compliance", True),
        ("9.2", "Canonical Source Map", True),
        ("9.3", "Reporting Surface and Runtime Dimensions", True),
        ("9.4", "Results PNG Evidence and Descriptions", True),
        ("10", "Known Issues and Risk Register", False),
        ("11", "30 / 60 / 90 Day Recommendations", False),
        ("11.1", "Next 30 Days", True),
        ("11.2", "Next 60 Days", True),
        ("11.3", "Next 90 Days", True),
    ]
    for num, title, sub in entries:
        _toc_line(doc, num, title, sub=sub)


# ══════════════════════════════════════════════════════════════════════════════
# Chapter 1 — Executive Summary
# ══════════════════════════════════════════════════════════════════════════════

def _ch1(doc: Document) -> None:
    _page_break(doc)
    _h1(doc, "Chapter 1 — Executive Summary")
    _body(
        doc,
        "StockAI is an internal market research and technical-analysis platform designed for India "
        "equities, US equities, indices, and cryptocurrency assets. The platform provides research "
        "signals, setup candidates, watchlist recommendations, and backtested setups — all intended "
        "for human review only. It does not guarantee profits, does not provide personalised "
        "investment advice, and does not execute live trades.",
    )
    _body(
        doc,
        "As of May 2026, the platform has successfully completed fifteen implementation phases "
        "covering the full research pipeline: from raw market data ingestion through explainable "
        "AI signal generation, paper-trading simulation, daily intelligence reports, monitoring, "
        "automated backup, and disaster-recovery rehearsal.",
    )
    _body(
        doc,
        "The platform remains intentionally sandboxed. Real-money execution and auto-order placement "
        "are hard-gated and fail-closed at the configuration level via runtime validators in "
        "config/settings.py that cannot be bypassed without explicit multi-step configuration changes.",
    )

    _h2(doc, "1.1  What the Project Is")
    _body(
        doc,
        "StockAI is a research operating system for repeatable, audit-backed market analysis. "
        "It unifies ingestion, quality controls, feature and pattern construction, setup scoring, "
        "backtesting, model ranking, explainable signal generation, simulation, and reporting into "
        "a single architecture so analysis quality does not depend on ad-hoc manual steps.",
    )
    _body(
        doc,
        "The system converts noisy market inputs into structured research artifacts with clear lineage. "
        "Each stage persists outputs and audit metadata so stakeholders can verify where conclusions "
        "came from, which controls were active, and what evidence supported each recommendation.",
    )

    _h2(doc, "1.2  Why the Project Exists")
    _body(
        doc,
        "The project addresses a core engineering problem: fragmented analytics workflows across scripts, "
        "notebooks, and disconnected tools produced inconsistent results and weak governance. "
        "StockAI introduces a deterministic, orchestrated lifecycle that makes outputs reproducible, "
        "reviewable, and operationally accountable.",
    )
    _body(
        doc,
        "A second purpose is controlled innovation under strict risk boundaries. The platform enables "
        "rapid improvement of research logic and model governance while preserving fail-closed execution "
        "controls that block live trade routing by default.",
    )

    _h2(doc, "1.3  Architecture-First Design Principles")
    _table(doc,
        ["Principle", "Rationale", "Implementation"],
        [
            ["Safety before automation", "Avoid unintended live execution", "Hard-blocked money flags, kill-switch defaults, explicit environment confirmation"],
            ["Deterministic pipeline", "Ensure reproducible output", "Scheduled orchestration, idempotent reruns, persisted stage artifacts"],
            ["Explainability first", "Keep human review meaningful", "Evidence-backed signal construction and rejection reason contracts"],
            ["Quality-gated progression", "Stop bad state propagation", "OHLCV validation and stale/incomplete data blocking"],
            ["Operational observability", "Support accountability and debugging", "Metrics, audit logs, deep health probes, report metadata lineage"],
        ],
    )

    _h2(doc, "1.4  Key Metrics at a Glance")
    _table(doc,
        ["Metric", "Value", "Status"],
        [
            ["Registered Assets", "35 (US/India Equities, Crypto, Global Indices)", "Operational"],
            ["Historical Price Bars", "27,313 daily OHLCV bars", "Operational"],
            ["Historical Depth", "1,095 calendar days (3 years)", "Operational"],
            ["E2E Signal Latency — TCS (India)", "530 ms", "Within 2 s SLA"],
            ["E2E Signal Latency — AAPL (US)", "480 ms", "Within 2 s SLA"],
            ["Database Query Latency", "78 ms", "Healthy"],
            ["Redis Cache Latency", "4 ms", "Healthy"],
            ["ML Signal Confidence (latest sample)", "0.765", "Operational"],
            ["Completed Implementation Phases", "15 of 15 MVP phases", "Complete"],
            ["Documentation Metadata Coverage", "142 / 142 files normalised", "100% Compliant"],
            ["Real-Money Trading", "DISABLED (hard-gated)", "Enforced"],
        ],
    )
    _body(
        doc,
        "Evidence note: quantitative values are the latest validated audit snapshot published in "
        "docs/PLATFORM_AUDIT_LOG.md for 2026-05-11. They are operational sandbox metrics, "
        "not live brokerage or profit-performance claims.",
    )


# ══════════════════════════════════════════════════════════════════════════════
# Chapter 2 — Platform Overview and Product Boundary
# ══════════════════════════════════════════════════════════════════════════════

def _ch2(doc: Document) -> None:
    _page_break(doc)
    _h1(doc, "Chapter 2 — Platform Overview and Product Boundary")
    _body(
        doc,
        "StockAI is classified as an internal research platform and not a live brokerage or advisory "
        "product. The product boundary is defined and enforced at multiple layers of the system.",
    )

    _h2(doc, "2.1  Product Boundary and Non-Goals")
    _body(
        doc,
        "StockAI produces research intelligence and simulation artifacts, not broker execution. "
        "Its contract is to improve decision quality through explainable, evidence-backed analysis "
        "while keeping final action authority with human operators.",
    )
    _body(
        doc,
        "This boundary is architectural rather than purely policy-driven. Runtime configuration, "
        "service contracts, and release gates are designed so research workflows remain available "
        "while live execution paths stay disabled unless multiple explicit controls are changed.",
    )

    _h2(doc, "2.2  Core User Workflow Model")
    _body(
        doc,
        "The user workflow is a sequence of accountable handoffs: ingest and validate data, build "
        "features and patterns, evaluate setups and risk-reward, fuse technical and sentiment evidence, "
        "publish explainable signals, and consume outputs through reports, dashboards, and audits.",
    )
    _body(
        doc,
        "This model supports both scheduled automation and on-demand investigation. Teams can run "
        "daily platform cycles while drilling into symbol-level diagnostics, quality status, and "
        "decision rationale when anomalies or strategy questions arise.",
    )

    _table(doc,
        ["Current Capability", "Boundary"],
        [
            ["Research signals and setup candidates", "Human review only"],
            ["Paper-trading simulation", "Enabled with low-risk controls"],
            ["Backtesting and walk-forward validation", "Historical analysis only"],
            ["Daily intelligence reports", "Internal use"],
            ["Real-money order routing", "Disabled by safety gates"],
            ["Personalized financial advice", "Out of scope"],
            ["Exchange/news data redistribution", "Out of scope unless licensed"],
        ],
    )

    _h2(doc, "2.3  Safety Guardrails (Current State)")
    _table(doc,
        ["Setting", "Current Value", "Enforcement Mechanism"],
        [
            ["ENABLE_REAL_MONEY_TRADING", "false", "Hard-blocked by validate_safety_gates()"],
            ["ENABLE_AUTO_ORDER", "false", "Hard-blocked by validate_safety_gates()"],
            ["ENABLE_LIVE_TRADING", "false (default)", "Fail-closed default; must be explicitly enabled"],
            ["LIVE_TRADING_KILL_SWITCH", "true", "Must be set false before live trading allowed"],
            ["LIVE_TRADING_ENVIRONMENT_CONFIRMED", "false", "Must be set true before live trading allowed"],
            ["LIVE_BROKER_ADAPTER", "none", "No broker adapter connected"],
            ["ENABLE_PAPER_TRADING", "true", "Simulation only, low-risk controls enforced"],
        ],
    )
    _body(doc, "Source: config/settings.py — validate_safety_gates()")


# ══════════════════════════════════════════════════════════════════════════════
# Chapter 3 — System Architecture
# ══════════════════════════════════════════════════════════════════════════════

def _ch3(doc: Document) -> None:
    _page_break(doc)
    _h1(doc, "Chapter 3 — System Architecture")
    _body(
        doc,
        "StockAI is deployed as a fully containerised microservices stack defined by docker-compose.yml. "
        "The stack enforces strict public/private network segregation: only the frontend dashboard "
        "(port 3005) and the FastAPI REST API (port 8000) are exposed on the public network. All "
        "backend services communicate exclusively over an isolated private Docker bridge network.",
    )

    _h2(doc, "3.1  End-to-End Data and Signal Lifecycle")
    _body(
        doc,
        "The architecture is a staged lifecycle that transforms raw market inputs into explainable "
        "research outputs. Each stage has bounded responsibility, durable outputs, and explicit "
        "failure behavior to prevent silent propagation of invalid state.",
    )
    _table(doc,
        ["Stage", "Responsibilities", "Persistence and Controls"],
        [
            ["Ingestion and routing", "Resolve symbols, enforce compliance, fetch from provider graph", "Source attempts audited; unsupported paths blocked"],
            ["Quality and normalization", "Validate OHLCV integrity, freshness, action adjustments", "Quality state can block downstream signal/paper-trade generation"],
            ["Features and patterns", "Compute indicators, derived features, pattern events", "Artifacts persisted for deterministic reruns"],
            ["Setup and backtest", "Checklist scoring, risk-reward checks, walk-forward evaluation", "Promotion and confidence tied to historical evidence"],
            ["Signal fusion and explanation", "Combine technical, sentiment, and performance evidence", "Signal payload includes explainable reason and rejection semantics"],
            ["Reporting and operations", "Generate reports, metrics, audits, and health state", "Monitoring and backup pipelines close operational feedback loop"],
        ],
    )

    _h2(doc, "3.2  Runtime Container Stack")
    _table(doc,
        ["Service", "Role", "Network", "Host Port"],
        [
            ["api", "FastAPI REST API, Prometheus metrics, auth, orchestration", "Public + Private", "8000"],
            ["frontend", "Nginx-served vanilla JS/CSS dashboard", "Public", "3005"],
            ["postgres", "PostgreSQL + TimescaleDB (time-series store)", "Private", "—"],
            ["redis", "Celery broker and result backend", "Private", "—"],
            ["minio", "S3-compatible artifact store (reports, backups, MLflow)", "Private", "9001 (console, localhost only)"],
            ["mlflow", "Model tracking and artifact registry", "Private", "—"],
            ["celery-worker", "General asynchronous task execution", "Private", "—"],
            ["celery-beat", "Scheduled job dispatcher", "Private", "—"],
            ["india-data-worker", "One-shot India equities ingestion container", "Private", "—"],
            ["crypto-data-worker", "One-shot crypto ingestion container", "Private", "—"],
            ["flower", "Celery worker monitoring UI", "Public + Private", "5555"],
            ["prometheus", "Metrics scraping from API /metrics endpoint", "Private", "9090"],
            ["grafana", "Provisioned operational dashboards", "Public + Private", "3002"],
        ],
    )

    _h2(doc, "3.3  API Surface")
    _body(
        doc,
        "The FastAPI application is assembled in services/api/main.py with CORS, gzip compression, "
        "structured request logging, global exception handling, /health endpoint, and mounted "
        "Prometheus /metrics. Production-like environments attach get_current_user dependencies "
        "to all protected routers.",
    )
    _table(doc,
        ["Prefix", "Responsibility"],
        [
            ["/api/v1/auth", "Token login and current-user identity"],
            ["/api/v1/assets", "Asset registration, lookup, OHLCV helpers, index constituent views"],
            ["/api/v1/ingest", "On-demand ingestion, market-specific triggers, auto-sync job status"],
            ["/api/v1/features", "Feature build and feature history access"],
            ["/api/v1/models", "Model training, registry listing, lifecycle, promotion, governance history"],
            ["/api/v1/predictions", "Prediction history and latest prediction lookup"],
            ["/api/v1/reasoning", "Decision agent and market-state analysis endpoints"],
            ["/api/v1/signals", "Signal listing, latest signal, and signal generation"],
            ["/api/v1/backtest", "Walk-forward and setup backtest execution"],
            ["/api/v1/reports", "Daily report generation, listing, content, and export"],
            ["/api/v1/automation", "Rules, bots, bot logs, kill switch, WebSocket telemetry"],
            ["/api/v1/paper-trades", "Paper trade history, dashboard, kill switch, auto-bot controls"],
            ["/api/v1/alerts", "Alert creation, history, execution, and deletion"],
            ["/api/v1/governance", "Human approval request lifecycle"],
            ["/api/v1/sentiment", "Symbol sentiment and market overview"],
            ["/api/v1/audit", "Data-source and signal audit reads"],
            ["/api/v1/system", "Deep health, system info, corporate-action apply and rollback"],
        ],
    )

    _h2(doc, "3.4  Core Module Layers")
    _table(doc,
        ["Layer", "Key Modules", "Main Responsibilities"],
        [
            ["Configuration & Safety", "config/settings.py", "Environment schema, database/Redis/MinIO/MLflow URLs, safety blocks"],
            ["Assets & Calendars", "market_ai/data/assets/*", "Symbol registry, resolver, NSE/BSE/NYSE/NASDAQ calendars, UTC normalisation"],
            ["Data Sources", "market_ai/data/sources/*", "yfinance, Stooq, Alpha Vantage, CCXT, CoinGecko, Angel, Zerodha, BSE Bhavcopy"],
            ["Data Actions", "market_ai/data/actions/*", "EOD ingestion helpers, backfill orchestration, corporate action processing"],
            ["Data Quality", "market_ai/data/quality/*, market_ai/data/blocking_guard.py", "OHLCV validation, live quality gate, signal-blocking decisions"],
            ["Features & Patterns", "market_ai/features/*", "Technical indicators, derived features, swing points, candlestick/chart patterns"],
            ["Setups & Risk", "market_ai/strategies/*, market_ai/risk/*, market_ai/playbooks/*", "8-point checklist, setup validation, RRR, position sizing, news integration"],
            ["Backtesting", "market_ai/backtesting/*", "Cost model, walk-forward backtesting, bias controls, promotion rules"],
            ["News & Sentiment", "market_ai/news/*, market_ai/sentiment/*", "SSRF-protected RSS feed fetch, deduplication, FinBERT sentiment, event classification"],
            ["Signals", "market_ai/signals/*", "Weighted scoring, rejection rules, signal contract normalisation, explainable evidence builder"],
            ["ML Models", "market_ai/models/*", "LGBM, CatBoost, XGBoost, ANN, CNN, CNN-BiLSTM, LSTM, Transformer, Stacking ensemble"],
            ["Automation", "market_ai/automation/*", "Rules engine, DCA/grid/signal bots, safety-checked simulated execution"],
            ["Reporting & Notifications", "market_ai/reporting/*, market_ai/notifications/*", "Daily reports (HTML/JSON/Markdown), MinIO upload, Telegram/webhook dispatch"],
            ["Monitoring", "market_ai/monitoring/*", "Feature drift checks, Prometheus counters/histograms, deep health check orchestration"],
        ],
    )

    _h2(doc, "3.5  Data and Storage Design")
    _body(
        doc,
        "The canonical online store is PostgreSQL + TimescaleDB. The ORM model list in "
        "market_ai/db/models.py defines the following tables:",
    )
    tables = [
        "users", "assets", "ohlcv_bars", "data_source_audit", "features",
        "predictions", "signals", "model_registry", "data_quality_checks",
        "corporate_actions", "technical_indicators", "pattern_events",
        "trading_setups", "backtest_runs", "backtest_trades", "news_events",
        "company_sources", "event_impacts", "chart_annotations", "reports",
        "audit_logs", "human_approvals", "automation_rules", "bots",
        "bot_logs", "paper_trades",
    ]
    _body(doc, "  •  " + "   •  ".join(tables))
    _body(
        doc,
        "TimescaleDB hypertables (created by migrations): ohlcv_bars, technical_indicators, "
        "pattern_events. MinIO stores generated report artifacts, backup payloads, and MLflow "
        "model artifacts. Redis holds Celery queue state and selected task telemetry. "
        "stockai_training.db is a local SQLite offline training cache managed by "
        "market_ai/data/training_store.py and the audit/repair scripts.",
    )

    _h2(doc, "3.6  Background Processing and Pipeline")
    _body(
        doc,
        "Celery is configured in services/worker/celery_app.py with Redis as both broker and "
        "result backend. A single PipelineOrchestrator coordinates end-to-end batch processing, "
        "tracking state and stage outcomes in pipeline_runs and pipeline_asset_results. "
        "Idempotency is enforced via unique constraints (uq_prediction_snapshot, "
        "uq_signal_snapshot, uq_feature_snapshot) and input hashing.",
    )
    _table(doc,
        ["Schedule Key", "Task", "Frequency"],
        [
            ["ingest-us-equities-daily", "ingest_all_us_equities", "Mon–Fri 21:00 UTC"],
            ["ingest-india-equities-daily", "ingest_all_india_equities", "Mon–Fri 10:30 UTC"],
            ["ingest-crypto-4h", "ingest_all_crypto", "Every 4 hours (24/7)"],
            ["validate-india-eod-daily", "validate_india_eod", "Mon–Fri 11:30 UTC"],
            ["check-feature-drift-daily", "run_drift_check", "Daily 02:00 UTC"],
            ["database-backup-daily", "run_db_backup", "Daily 03:00 UTC"],
            ["model-retraining-weekly", "retrain_all_models", "Sunday 04:00 UTC"],
            ["generate-daily-report", "generate_daily_report", "Daily 06:00 UTC"],
            ["scan-and-generate-setups", "scan_and_generate_setups", "Daily"],
            ["generate-daily-signals", "generate_daily_signals", "Daily 12:00 UTC"],
            ["process-corporate-actions-daily", "process_pending_actions", "Daily"],
            ["auto-trade-signal-scan", "auto_trade_scan", "Periodic"],
            ["auto-trade-close-check", "auto_trade_close_check", "Periodic"],
            ["run-pipeline-once", "run_pipeline_once", "On-demand / scheduled"],
        ],
    )
    _h2(doc, "3.7  Visual Evidence and Service Entry Points")
    _image(
        doc,
        "results/01_dashboard.png",
        "Figure 3.1 - Research dashboard showing the main analyst workspace, market index side rail, and sandbox status.",
    )
    _table(doc,
        ["Service", "URL", "Purpose"],
        [
            ["API + Swagger UI", "http://localhost:8000/docs", "FastAPI REST API interactive documentation"],
            ["Frontend Dashboard", "http://localhost:3005", "Vanilla JS/CSS research dashboard"],
            ["Grafana Dashboards", "http://localhost:3002", "Operational monitoring dashboards"],
            ["MLflow Tracking", "http://localhost:5001", "Model registry and experiment tracking UI"],
            ["MinIO Console", "http://localhost:9001", "S3-compatible artifact and report storage console"],
            ["Flower Worker Monitor", "http://localhost:5555", "Celery worker and task queue monitoring"],
            ["Prometheus Metrics", "http://localhost:9090", "Raw metric scraper and query interface"],
        ],
    )


# ══════════════════════════════════════════════════════════════════════════════
# Chapter 4 — Implementation Status
# ══════════════════════════════════════════════════════════════════════════════

def _ch4(doc: Document) -> None:
    _page_break(doc)
    _h1(doc, "Chapter 4 — Implementation Status")
    _body(
        doc,
        "All fifteen MVP implementation phases have been completed as of May 2026. "
        "The following tables summarise the phase history and feature coverage across "
        "the full platform scope.",
    )
    _body(
        doc,
        "Implementation status in this report is treated as verifiable runtime capability, not "
        "feature declaration. A capability is considered mature only when it has module ownership, "
        "observable execution behavior, durable outputs, and alignment with operational gates.",
    )
    _body(
        doc,
        "This chapter therefore combines phase progression, feature matrices, and user-facing "
        "evidence surfaces to show implementation depth from backend contract to operator workflow.",
    )

    _h2(doc, "4.1  Completed Phases")
    _table(doc,
        ["Phase", "Title", "Status"],
        [
            ["1", "Infrastructure Foundation (Docker Compose Stack)", "Complete"],
            ["2", "Data Foundation and Environment Safety Gates", "Complete"],
            ["3", "Authentication and RBAC", "Complete"],
            ["4", "Private Container Hardening and Reverse Proxy", "Complete"],
            ["5", "Centralised Production-Grade Audit Logger", "Complete"],
            ["6", "Market Calendar Engine (NSE, BSE, NYSE, NASDAQ)", "Complete"],
            ["7", "UTC Timestamp Normalisation and Double Timestamp Model", "Complete"],
            ["8", "Core Relational and Time-Series Schemas (TimescaleDB)", "Complete"],
            ["9", "EOD Market Ingestion Workers (Celery + yfinance APIs)", "Complete"],
            ["10", "Technical Indicator Engine", "Complete"],
            ["11", "Candlestick and Chart Pattern Detection", "Complete"],
            ["12", "Setup Playbooks and Risk-Reward Engine", "Complete"],
            ["13", "Backtesting and Walk-Forward Validation", "Complete"],
            ["14", "ML Model Training, Registry, and Governance", "Complete"],
            ["15", "Training Cache Canonicalisation and Audit Gate", "Complete"],
            ["16–20", "News, Sentiment, Signal Fusion, Paper Trading Bots", "Complete"],
            ["21–25", "Reports, Notifications, Frontend, Monitoring, DR Rehearsal", "Complete"],
            ["46–47", "Multi-Source Collection Expansion and Provider Catalog", "Complete"],
        ],
    )

    _h2(doc, "4.2  Feature Coverage Summary")
    _table(doc,
        ["Feature Area", "Implementation Depth", "Key Capabilities"],
        [
            ["Data Ingestion", "Full", "US, India, Crypto, Index; EOD and backfill; 8+ providers; source fallback trail"],
            ["Data Quality", "Full", "OHLCV validation, blocking guard, 6 quality status levels"],
            ["Corporate Actions", "Full", "Splits, bonuses, dividends; backward price adjustment engine"],
            ["Technical Indicators", "Full", "SMA, EMA, Bollinger Bands, RSI, MACD, Aroon, Stochastic, OBV, ADX, CCI"],
            ["Derived Features", "Full", "Distance-from-MA, price spread, MA zone, volatility expansion state"],
            ["Candlestick Patterns", "Full", "Single, 2-candle, and 3-candle pattern families"],
            ["Chart Patterns", "Full", "Double Top/Bottom, Head & Shoulders, Flags, Triangles, Wedges, Pennants"],
            ["Setup Playbooks", "Full", "Anish Singh Thakur 8-point checklist; Power of Stocks setups"],
            ["Risk-Reward Engine", "Full", "Entry, stop-loss, targets, RRR calculation, position sizing"],
            ["Backtesting", "Full", "Walk-forward (TimeSeriesSplit), cost model, look-ahead bias controls"],
            ["News & Events", "Full", "SSRF-protected RSS, deduplication, symbol entity mapping"],
            ["Sentiment Analysis", "Full", "FinBERT + rule fallback, event classification, impact scoring"],
            ["Signal Generation", "Full", "Weighted multi-factor scoring, explainable evidence builder, rejection rules"],
            ["ML Governance", "Full", "LGBM, CatBoost, XGBoost, ANN, CNN-BiLSTM; MLflow tracking; human approval"],
            ["Paper Trading Bots", "Full", "DCA, grid, signal-triggered bots; kill switch; simulated execution"],
            ["Daily Reports", "Full", "HTML/JSON/Markdown output; MinIO upload; PostgreSQL report metadata"],
            ["Notifications", "Full", "Telegram and webhook dispatch"],
            ["Frontend Dashboard", "Full", "Vanilla JS/CSS; 8+ views; Lightweight Charts; command palette"],
            ["Monitoring & Observability", "Full", "Prometheus counters/histograms, Grafana dashboards, deep health endpoint"],
            ["Backup & Disaster Recovery", "Full", "Encrypted DB backups to MinIO, restore scripts, DR rehearsal documented"],
            ["Training Cache", "Full", "SQLite offline cache, audit/repair scripts, readiness gate in health runner"],
        ],
    )
    _h2(doc, "4.3  User-Facing Evidence Views")
    _body(
        doc,
        "Phase expansion entries are interpreted as contract-safe extension of existing architecture. "
        "Optional adapters and provider growth are introduced in fail-closed mode so baseline runtime "
        "stability remains intact while analytical capability broadens.",
    )
    _body(
        doc,
        "The screenshots below show the implemented frontend surfaces that correspond to the "
        "feature coverage table. They are included here as chapter evidence rather than as a separate evidence section.",
    )
    _image(
        doc,
        "results/02_assets.png",
        "Figure 4.1 - Asset registry and on-demand price ingester for multi-asset coverage.",
    )
    _image(
        doc,
        "results/04_automation_bots.png",
        "Figure 4.2 - Automation and bot management screen with simulated strategy controls.",
    )
    _image(
        doc,
        "results/05_ai_alerts.png",
        "Figure 4.3 - AI alerts ledger for persisted research-signal telemetry.",
    )
    _image(
        doc,
        "results/06_paper_trades.png",
        "Figure 4.4 - Paper trading tracker with low-risk guard state and simulated PnL cards.",
    )


# ══════════════════════════════════════════════════════════════════════════════
# Chapter 5 — Operational Health and Audit
# ══════════════════════════════════════════════════════════════════════════════

def _ch5(doc: Document) -> None:
    _page_break(doc)
    _h1(doc, "Chapter 5 — Operational Health and Audit")
    _body(
        doc,
        "The following health metrics were captured from a live container environment "
        "during the last published audit (2026-05-11). All values represent directly measured "
        "readings from the operational sandbox. Source: docs/PLATFORM_AUDIT_LOG.md.",
    )
    _body(
        doc,
        "Operational health is evaluated as controlled correctness under mixed workloads, not only "
        "service uptime. A healthy posture requires acceptable latency, queue stability, intact safety "
        "controls, and successful quality/governance gate execution.",
    )
    _body(
        doc,
        "Audit values in this chapter are point-in-time measurements and should be interpreted as "
        "sandbox evidence snapshots, not forward guarantees. Refresh cadence is required after major "
        "dependency or workflow changes.",
    )

    _h2(doc, "5.1  Audit Snapshot (May 2026)")
    _table(doc,
        ["Category", "Finding", "Status"],
        [
            ["Overall Audit Result", "PASSED — Operational Sandbox", "Green"],
            ["Registered Assets", "35 assets (US/India equities, crypto, global indices)", "Green"],
            ["Total OHLCV Bars Ingested", "27,313 daily bars", "Green"],
            ["Historical Depth", "1,095 calendar days (3 years)", "Green"],
            ["Configuration Safety Gate", "Passed — sandbox compliance enforced", "Green"],
            ["Training Cache Repair Gate", "Passed — no duplicate buckets detected", "Green"],
            ["Training Cache Audit Gate", "Passed — no blocked or stale slices", "Green"],
            ["Ruff Linter Gate", "Passed — no blocking style or syntax issues", "Green"],
            ["Deep Health Endpoint", "/api/v1/system/health/deep → status: healthy", "Green"],
            ["Celery Queue Backlog", "0 — queue clear at audit time", "Green"],
            ["Active ML Signal Recorded", "Signal ID 60, confidence 0.765 (INDIA_EQ_TCS)", "Green"],
            ["Exchange API Keys (Angel/Zerodha)", "Not configured — expected for sandbox scope", "Expected Warning"],
            ["Whole-Suite Pytest Mock Warning", "Isolated unawaited-coroutine warning in concurrent fixtures only", "Non-blocking"],
        ],
    )

    _h2(doc, "5.2  Latency Benchmark")
    _table(doc,
        ["Component", "Checked Endpoint", "Measured Latency", "Status"],
        [
            ["PostgreSQL / TimescaleDB", "Database connection pool", "78 ms", "Healthy"],
            ["Redis Cache", "Cache key retrieves", "4 ms", "Healthy"],
            ["MinIO Object Storage", "Object retrieval bounds", "150 ms", "Healthy"],
            ["MLflow Tracking Registry", "Experiment tracking endpoints", "20 ms", "Healthy"],
            ["Signal Engine — TCS (India EQ)", "E2E signal generation roundtrip", "530 ms", "Optimal (< 2 s SLA)"],
            ["Signal Engine — AAPL (US EQ)", "E2E signal generation roundtrip", "480 ms", "Optimal (< 2 s SLA)"],
        ],
    )

    _h2(doc, "5.3  Quality and Governance Gates")
    _body(
        doc,
        "The project health runner (scripts/project_health.py) enforces a local-first "
        "gate pipeline before any commit or release. All six gates must pass before a release "
        "is considered healthy:",
    )
    for gate in [
        "Ruff — static linting and style enforcement across the full codebase",
        "Unit tests — pytest tests/unit, exit code 0 required",
        "Configuration safety gate — validates safety flags and required configuration file presence",
        "Training cache repair gate — compacts duplicate SQLite buckets, enforces max-age limits",
        "Training cache audit gate — validates each symbol/timeframe slice for minimum rows and staleness threshold",
        "Docker integration gate (--scope full) — full stack smoke tests via docker-compose.integration.yml",
    ]:
        _bullet(doc, gate)
    _image(
        doc,
        "results/08_system.png",
        "Figure 5.1 - System health monitor showing database, Redis, MinIO, paper-trading, and broker safety state.",
    )
    _table(doc,
        ["Evidence Source", "File / Location", "Data Provided"],
        [
            ["Project health gate", "scripts/project_health.py", "Gate status, pass/fail behavior, and local release checks"],
            ["Platform audit snapshot", "docs/PLATFORM_AUDIT_LOG.md", "Validated May 2026 asset, latency, and health metrics"],
            ["Safety enforcement", "config/settings.py", "Runtime guard flags and validate_safety_gates() behavior"],
            ["Database schema", "market_ai/db/models.py", "Tables for signals, reports, audit logs, paper trades, and governance"],
        ],
    )
    _body(
        doc,
        "Expected sandbox warnings are tracked as explicit residual risk metadata so teams can "
        "distinguish known environment constraints from genuine regressions during release review.",
    )


# ══════════════════════════════════════════════════════════════════════════════
# Chapter 6 — Security and Safety Posture
# ══════════════════════════════════════════════════════════════════════════════

def _ch6(doc: Document) -> None:
    _page_break(doc)
    _h1(doc, "Chapter 6 — Security and Safety Posture")
    _body(
        doc,
        "Security and safety are implemented as layered architecture controls rather than single-point "
        "protections. Identity boundaries, network isolation, ingestion hardening, and runtime policy "
        "validators work together to preserve the research-only operating model.",
    )
    _body(
        doc,
        "The platform favors deny-by-default semantics on execution-sensitive paths. This keeps safety "
        "state explicit, observable, and auditable while allowing continuous research and simulation workflows.",
    )

    _h2(doc, "6.1  Safety Guards")
    _body(
        doc,
        "Real-money trading and auto-order placement are hard-blocked by runtime validators in "
        "config/settings.py. The validate_safety_gates() function is called at startup and "
        "enforces five independent conditions that must all be satisfied before any live order "
        "path can be activated. These guards cannot be bypassed without explicit multi-step "
        "configuration changes.",
    )
    _body(
        doc,
        "Required conditions before live trading is allowed: "
        "(1) ENABLE_REAL_MONEY_TRADING=true, "
        "(2) ENABLE_AUTO_ORDER=true, "
        "(3) LIVE_TRADING_KILL_SWITCH=false, "
        "(4) LIVE_TRADING_ENVIRONMENT_CONFIRMED=true, "
        "(5) LIVE_BROKER_ADAPTER points to a configured adapter. "
        "All five are currently in the blocked/unconfigured state.",
    )

    _h2(doc, "6.2  Authentication and RBAC")
    for item in [
        "JWT token authentication implemented in market_ai/security/auth.py.",
        "Role-based access control: admin, user, and read-only scope levels.",
        "Protected API routers use get_current_user dependency injection on all sensitive endpoints.",
        "Audit trail written for login events, failed authentication attempts, and governance actions.",
        "Object-level authorisation applied on model promotion, approval, and paper-trade endpoints.",
    ]:
        _bullet(doc, item)

    _h2(doc, "6.3  Network Segregation")
    for item in [
        "Only the FastAPI API (port 8000) and Frontend Dashboard (port 3005) are on the public network.",
        "PostgreSQL, Redis, MinIO, MLflow, and Celery workers are on an isolated private Docker bridge network.",
        "MinIO console is bound to localhost:9001 — inaccessible from external networks.",
        "CORS allowlist enforced; default configuration allows only http://localhost:3005.",
        "SSRF protection implemented via market_ai/security/ssrf.py for all external RSS and news fetch calls.",
        "News domain allowlist prevents arbitrary outbound HTTP requests to unlisted hosts.",
        "Data-licence mode (DATA_LICENSE=internal) blocks intraday data requests in the default configuration.",
    ]:
        _bullet(doc, item)

    _h2(doc, "6.4  Governance and Release-Gate Integration")
    _body(
        doc,
        "Security and safety posture is continuously re-validated by project health gates, not left as "
        "static documentation. Linting, tests, configuration safety, and training-cache integrity checks "
        "run together to prevent policy drift between design intent and executable release criteria.",
    )


# ══════════════════════════════════════════════════════════════════════════════
# Chapter 7 — Data Ingestion and Coverage
# ══════════════════════════════════════════════════════════════════════════════

def _ch7(doc: Document) -> None:
    _page_break(doc)
    _h1(doc, "Chapter 7 — Data Ingestion and Coverage")
    _body(
        doc,
        "Data ingestion is fully automated via Celery Beat scheduled tasks. All timestamps are "
        "normalised to UTC and stored with both a source-originated timestamp and a system fetch "
        "timestamp (double-timestamp model) to prevent look-ahead bias in ML feature computation.",
    )
    _body(
        doc,
        "Ingestion operates as a policy-aware orchestration layer: symbol resolution, market-calendar "
        "logic, provider routing, and compliance checks execute before downstream acceptance. "
        "This prevents invalid or policy-incompatible data from contaminating research pipelines.",
    )
    _body(
        doc,
        "Reliability is implemented through explicit failure semantics and persisted source-attempt "
        "metadata. Unsupported symbols, empty provider payloads, and quality-gated failures are "
        "recorded with traceable outcomes rather than silently coerced into success states.",
    )

    _h2(doc, "7.1  Ingestion Schedule")
    _table(doc,
        ["Market", "Primary Source", "Frequency", "Post-Close Trigger (UTC)"],
        [
            ["US Equities", "yfinance / Stooq / Alpha Vantage", "Daily", "21:00"],
            ["India Equities", "yfinance / BSE Bhavcopy / Angel / Zerodha", "Daily", "10:30"],
            ["Cryptocurrency", "CCXT (Binance, Kraken, etc.) / CoinGecko", "Every 4 hours", "24/7"],
            ["Global Indices", "yfinance", "Daily", "After market close"],
            ["Corporate Actions", "Exchange feeds", "Daily", "11:30 (India EOD validation)"],
            ["News & Events", "SSRF-protected RSS feeds", "Periodic ingest task", "Multiple daily"],
        ],
    )

    _h2(doc, "7.2  Data Sources")
    _table(doc,
        ["Source", "Asset Types Covered", "Module"],
        [
            ["yfinance (pin: >=0.2.40)", "US equities, India equities, global indices", "market_ai/data/sources/yahoo_client.py"],
            ["Stooq", "US equities (primary fallback)", "market_ai/data/sources/stooq_client.py"],
            ["Alpha Vantage", "US equities (macro enrichment)", "market_ai/data/sources/alpha_vantage_client.py"],
            ["CCXT (Binance/Kraken)", "Cryptocurrency spot", "market_ai/data/sources/ccxt_client.py"],
            ["CoinGecko", "Cryptocurrency, BTC dominance", "market_ai/data/sources/coingecko_client.py"],
            ["BSE Bhavcopy", "India equities (BSE EOD files)", "market_ai/data/sources/bse_bhavcopy_client.py"],
            ["NSE Reports", "India equities (NSE EOD)", "market_ai/data/sources/nse_reports_client.py"],
            ["Angel SmartAPI", "India equities (optional live feed)", "market_ai/data/sources/angel_smartapi_client.py"],
            ["Zerodha Kite Connect", "India equities (optional live feed)", "market_ai/data/sources/zerodha_client.py"],
        ],
    )
    _body(
        doc,
        "Important: yfinance must remain pinned to >=0.2.40. Older versions are permanently "
        "blocked by Yahoo's scraper protection. The yfinance client must not receive a standard "
        "requests.Session object — it relies on its internal curl_cffi browser-impersonating "
        "engine to prevent IP bans.",
    )


# ══════════════════════════════════════════════════════════════════════════════
# Chapter 8 — Machine Learning and Model Governance
# ══════════════════════════════════════════════════════════════════════════════

def _ch8(doc: Document) -> None:
    _page_break(doc)
    _h1(doc, "Chapter 8 — Machine Learning and Model Governance")
    _body(
        doc,
        "StockAI trains and evaluates a portfolio of model architectures for each asset's "
        "direction classification and return regression tasks. All training and promotion "
        "workflows are tracked in MLflow and gate-controlled through a human approval path.",
    )
    _body(
        doc,
        "The ML operating model is governance-first. Model outputs are consumed as research evidence "
        "alongside quality-state and risk context, not as autonomous execution triggers. This preserves "
        "human decision authority while still enabling broad model experimentation.",
    )
    _body(
        doc,
        "Lifecycle integrity is maintained through scheduled retraining, drift surveillance, and "
        "controlled promotion paths. The architecture assumes regime change and therefore enforces "
        "continuous reevaluation instead of static model trust.",
    )

    _h2(doc, "8.1  Model Families")
    _table(doc,
        ["Model", "Module", "Architecture / Purpose"],
        [
            ["LightGBM", "market_ai/models/lgbm_model.py", "Binary direction classifier and return regression; gradient boosting"],
            ["CatBoost", "market_ai/models/catboost_model.py", "Categorical-feature-native gradient boosting"],
            ["XGBoost", "market_ai/models/xgboost_model.py", "Gradient boosting baseline comparator"],
            ["Random Forest", "market_ai/models/random_forest_model.py", "Ensemble classification baseline"],
            ["ANN", "market_ai/models/ann_model.py", "Feedforward neural network"],
            ["CNN", "market_ai/models/cnn_model.py", "Conv1D feature extractor on windowed price sequences"],
            ["CNN-BiLSTM", "market_ai/models/cnn_bilstm.py", "Conv1D + Bidirectional LSTM + Attention (60-day sequences)"],
            ["LSTM", "market_ai/models/lstm_model.py", "Recurrent sequence model for temporal dependencies"],
            ["Transformer", "market_ai/models/transformer_model.py", "Attention-based sequence model"],
            ["Stacking Ensemble", "market_ai/models/stacking_model.py", "Meta-learner combining base model outputs"],
        ],
    )
    _image(
        doc,
        "results/03_models.png",
        "Figure 8.1 - Model registry and training orchestration controls for governed experimentation.",
    )

    _h2(doc, "8.2  Retraining Pipeline")
    for item in [
        "Models are retrained weekly (Sunday 04:00 UTC) via services/worker/tasks/training.py.",
        "MLflow tracks all experiments, hyperparameter sets, evaluation metrics, and artifact URIs.",
        "Model promotion requires explicit human approval via /api/v1/governance endpoints.",
        "Promoted models are recorded in model_registry with is_active=True.",
        "Feature drift is detected daily (02:00 UTC) using PSI (Population Stability Index) and KL divergence thresholds.",
        "The training cache is validated via the audit gate before each training run.",
        "Walk-forward validation (TimeSeriesSplit) ensures no future data leaks into training windows.",
        "Optuna is used for hyperparameter search across all tree-based and neural models.",
    ]:
        _bullet(doc, item)


# ══════════════════════════════════════════════════════════════════════════════
# Chapter 9 — Enterprise Documentation
# ══════════════════════════════════════════════════════════════════════════════

def _ch9(doc: Document) -> None:
    _page_break(doc)
    _h1(doc, "Chapter 9 — Enterprise Documentation, Frontend, and Reporting")
    _body(
        doc,
        "As part of the enterprise documentation refresh completed in May 2026, all 142 markdown "
        "documents in the docs/ directory were normalised with standard enterprise metadata headers. "
        "The normalisation contract is defined in docs/ENTERPRISE_DOCUMENTATION_BASELINE.md.",
    )
    _body(
        doc,
        "Documentation is treated as an engineering control surface rather than passive reference "
        "material. Canonical-source mapping and metadata discipline keep architecture and operations "
        "claims synchronized with implementation and release governance.",
    )

    _h2(doc, "9.1  Documentation Compliance")
    _table(doc,
        ["Metric", "Value"],
        [
            ["Total docs/ markdown files scoped", "142"],
            ["Files with normalised Status: metadata header", "142"],
            ["Files missing metadata after normalisation pass", "0"],
            ["Overall compliance rate", "100%"],
            ["Enterprise baseline contract", "docs/ENTERPRISE_DOCUMENTATION_BASELINE.md"],
            ["Root project report", "project_report.md"],
            ["Docs-mirror project report", "docs/project_report.md"],
            ["Wave 1 scope", "Core governance docs (README, architecture, process, audit, etc.)"],
            ["Wave 2 scope", "All docs/features/*.md (26 files), docs/phases/*.md (76 files), docs/phases/artifacts/*.md (22 files), 9 top-level docs"],
        ],
    )

    _h2(doc, "9.2  Canonical Source Map")
    _body(
        doc,
        "The following table defines the authoritative source for each documentation domain. "
        "Any conflicting claims in other documents should defer to these canonical sources.",
    )
    _table(doc,
        ["Domain", "Canonical File", "Document Class"],
        [
            ["Architecture and system design", "docs/ARCHITECTURE_SYSTEM_DESIGN.md", "Active"],
            ["Process and release governance", "docs/PROJECT_PROCESS.md", "Active"],
            ["Operational health evidence", "docs/PLATFORM_AUDIT_LOG.md", "Active"],
            ["Maintenance and operational runbooks", "docs/MAINTENANCE_MANUAL.md", "Active"],
            ["Product scope contract", "docs/TODO_CHECKLIST.md", "Active"],
            ["Enterprise documentation contract", "docs/ENTERPRISE_DOCUMENTATION_BASELINE.md", "Active"],
            ["Feature reference index", "docs/features/FEATURE_INDEX.md", "Reference"],
            ["Future product specification", "docs/FULL_TRADING_PLATFORM_SPECIFICATION.md", "Reference"],
            ["Phase implementation history", "docs/phases/*.md", "Historical"],
            ["Phase gate execution artifacts", "docs/phases/artifacts/*.md", "Historical"],
        ],
    )
    _h2(doc, "9.3  Reporting Surface and Runtime Dimensions")
    _body(
        doc,
        "The reporting workflow publishes daily intelligence artifacts and exposes them through "
        "the frontend report browser. Runtime report generation is implemented in market_ai/reporting/generator.py.",
    )
    _body(
        doc,
        "Reporting surfaces compress multi-dimensional runtime state into reviewable decision support "
        "views while preserving links to evidence, lineage, and audit context for deeper investigation.",
    )
    _image(
        doc,
        "results/07_ai_reports.png",
        "Figure 9.1 - AI reports browser and interactive preview surface for generated daily briefings.",
    )
    _table(doc,
        ["Runtime Dimension", "Short Data Included"],
        [
            ["Asset coverage", "Monitored asset count and latest data freshness by asset"],
            ["Data quality", "Failed and warning counts from data_quality_checks"],
            ["Research setups", "Active setup watchlist summary and setup status"],
            ["Signals", "Recent BUY, SELL, HOLD, and AVOID distribution"],
            ["Paper trading", "Open/closed trade counts, win rate, and cumulative PnL curve"],
            ["Model drift", "Recent feature_drift_detected audit events"],
        ],
    )

    _h2(doc, "9.4  Results PNG Evidence and Descriptions")
    _body(
        doc,
        "The following appendix-style subsection consolidates the full results PNG bundle used "
        "throughout this report for quick visual validation of core platform surfaces.",
    )
    _image(
        doc,
        "results/01_dashboard.png",
        "Figure 9.2 - Main dashboard showing market pulse, chart workspace, and research controls.",
    )
    _image(
        doc,
        "results/02_assets.png",
        "Figure 9.3 - Asset registry and ingestion panel for symbol onboarding and coverage checks.",
    )
    _image(
        doc,
        "results/03_models.png",
        "Figure 9.4 - Model registry and orchestration screen for governance and lifecycle review.",
    )
    _image(
        doc,
        "results/04_automation_bots.png",
        "Figure 9.5 - Automation and simulated bot controls with safety-guarded execution settings.",
    )
    _image(
        doc,
        "results/05_ai_alerts.png",
        "Figure 9.6 - AI alerts ledger showing persisted signal events and alert history.",
    )
    _image(
        doc,
        "results/06_paper_trades.png",
        "Figure 9.7 - Paper-trading surface with trade state, PnL cards, and risk controls.",
    )
    _image(
        doc,
        "results/07_ai_reports.png",
        "Figure 9.8 - AI report browser and preview interface for historical intelligence outputs.",
    )
    _image(
        doc,
        "results/08_system.png",
        "Figure 9.9 - System health view for service readiness, diagnostics, and safety-state visibility.",
    )


# ══════════════════════════════════════════════════════════════════════════════
# Chapter 10 — Risk Register
# ══════════════════════════════════════════════════════════════════════════════

def _ch10(doc: Document) -> None:
    _page_break(doc)
    _h1(doc, "Chapter 10 — Known Issues and Risk Register")
    _body(
        doc,
        "The following table records all known platform issues as of May 2026. "
        "All high-severity risks have been mitigated or resolved.",
    )
    _body(
        doc,
        "Risk classification separates architectural gaps, environment-level constraints, and expected "
        "sandbox limitations. This improves prioritization by focusing remediation effort on impact-bearing "
        "issues while maintaining transparency on known operational friction.",
    )
    _table(doc,
        ["Issue", "Severity", "Workaround / Mitigation", "Status"],
        [
            ["yfinance Yahoo scraper protection breaking data ingestion", "Medium", "Pin yfinance>=0.2.40; use native curl_cffi engine; never pass requests.Session to Ticker()", "Resolved"],
            ["Training cache duplicate buckets after worker restart", "Low", "Run repair_training_cache.py before each training run; covered by health gate", "Managed"],
            ["Docker Desktop Linux API intermittent HTTP 500 on image inspect/pull", "Low", "Retry health check once; escalate if persistent; treat as environment-level blocker", "Ongoing"],
            ["Pytest unawaited-coroutine warning in concurrent fixtures", "Low", "Run tests individually; warning not observed in isolated runs; all tests pass exit code 0", "Non-blocking"],
            ["Exchange API keys not configured (Angel SmartAPI / Zerodha)", "Low", "Expected for sandbox scope; configure only when enabling live data feeds", "Expected by design"],
            ["Architecture doc narrative overlap with FULL_PLATFORM_DOCUMENTATION.md", "Low", "ARCHITECTURE_SYSTEM_DESIGN.md designated canonical; other doc defers to it", "Managed"],
            ["Audit metrics snapshot dated 2026-05-11 (may become stale)", "Low", "Run full health gate and update PLATFORM_AUDIT_LOG.md after each major release", "Pending next release"],
            ["No remote CI/CD pipeline (local-first gate only)", "Medium", "Local scripts/project_health.py gate enforced; escalate before production deployment", "By design (MVP)"],
        ],
    )


# ══════════════════════════════════════════════════════════════════════════════
# Chapter 11 — 30 / 60 / 90 Day Recommendations
# ══════════════════════════════════════════════════════════════════════════════

def _ch11(doc: Document) -> None:
    _page_break(doc)
    _h1(doc, "Chapter 11 — 30 / 60 / 90 Day Recommendations")
    _body(
        doc,
        "The roadmap is sequenced for safety-preserving acceleration: refresh evidence and hygiene first, "
        "consolidate architectural and analytics maturity second, then scale automation and deployment "
        "readiness without weakening sandbox controls.",
    )

    _h2(doc, "11.1  Next 30 Days")
    for item in [
        "Execute a full project health gate run and publish a fresh PLATFORM_AUDIT_LOG.md snapshot with current-date evidence.",
        "Add a documentation consistency automation script that flags stale Last Reviewed dates and missing required metadata fields.",
        "Validate and repair broken internal markdown links across docs/ with a link-checker utility.",
        "Run a full integration test pass after ensuring Docker Desktop is stable on the target host.",
        "Add per-provider rate-limit configuration for all external data source clients to prevent IP bans.",
    ]:
        _numbered(doc, item)

    _h2(doc, "11.2  Next 60 Days")
    for item in [
        "Consolidate redundant architecture narrative: merge overlapping sections between ARCHITECTURE_SYSTEM_DESIGN.md and FULL_PLATFORM_DOCUMENTATION.md.",
        "Formalise a release-notes aggregation workflow producing a single CHANGELOG.md sourced from phase release notes.",
        "Expand paper-trading reporting to capture strategy-level win rates and equity drawdown curves.",
        "Implement a model champion/challenger comparison endpoint for governance-ready model selection.",
        "Add retry and dead-letter handling to the news ingestion and sentiment analysis pipeline tasks.",
    ]:
        _numbered(doc, item)

    _h2(doc, "11.3  Next 90 Days")
    for item in [
        "Automate weekly project report generation and distribution from the health gate and reporting pipeline output.",
        "Add CI/CD pipeline integration (GitHub Actions or equivalent) to replace local-only gate enforcement.",
        "Design and implement the live brokerage adapter boundary (future Phase 16+), keeping all safety hard-locks in place.",
        "Scale asset coverage from 35 to 100+ assets, validating ingestion throughput and quality gate performance.",
        "Add intraday (1 h / 4 h) data coverage where licensed data sources permit.",
    ]:
        _numbered(doc, item)
    doc.add_paragraph()
    end_p = doc.add_paragraph()
    end_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = end_p.add_run("— End of Report —")
    _font(r, BODY_PT, italic=True, color=GREY)


# ══════════════════════════════════════════════════════════════════════════════
# Legacy integrated evidence section, retained only for historical generator diffs.
# ══════════════════════════════════════════════════════════════════════════════

def _legacy_evidence_sources(doc: Document) -> None:
    _page_break(doc)
    _h1(doc, "Integrated Evidence Sources")
    _body(
        doc,
        "All factual claims in this report are grounded in the evidence sources listed below. "
        "No claims are made about live trading profits, broker execution quality, or "
        "guaranteed future performance.",
    )

    _h2(doc, "12.1  Primary Evidence Sources")
    _table(doc,
        ["Evidence Source", "File / Location", "Data Provided"],
        [
            ["Project health gate results", "scripts/project_health.py", "Gate status, durations, pass/fail counts for all six gates"],
            ["Platform audit snapshot", "docs/PLATFORM_AUDIT_LOG.md", "Asset counts, latency benchmarks, operational status (May 2026)"],
            ["Safety enforcement logic", "config/settings.py", "Guard flag values and validate_safety_gates() implementation"],
            ["Report data shape", "market_ai/reporting/generator.py", "Report dimensions and data aggregation logic"],
            ["Database schema", "market_ai/db/models.py", "Table definitions, evidence chain fields, JSON blob structures"],
            ["Architecture design", "docs/ARCHITECTURE_SYSTEM_DESIGN.md", "Service topology, module map, API surface, gap analysis"],
            ["Product scope contract", "docs/TODO_CHECKLIST.md", "MVP scope definition and completion status"],
            ["Enterprise doc contract", "docs/ENTERPRISE_DOCUMENTATION_BASELINE.md", "Metadata requirements, canonical source map, review cadence"],
        ],
    )

    _h2(doc, "12.2  Reporting Dimensions Available from Runtime")
    _body(
        doc,
        "market_ai/reporting/generator.py supports live collection of the following dimensions "
        "when the full Docker stack is running:",
    )
    for item in [
        "Total monitored assets and data freshness date per asset.",
        "Data quality failed/warning counts sourced from the DataQualityCheck table.",
        "Active setup watchlist summary sourced from the TradingSetup table.",
        "News sentiment distribution: positive / negative / neutral event counts.",
        "Recent signal distribution by SignalValue (BUY, SELL, HOLD, AVOID).",
        "Paper trade summary: open count, closed count, win rate, cumulative PnL curve.",
        "Model drift status via AuditLog (feature_drift_detected events in the last 7 days).",
        "Bot activity log: auto_trade_open, auto_trade_close, and order_placed events.",
    ]:
        _bullet(doc, item)

    _h2(doc, "12.3  Service Access URLs (Local Development)")
    _table(doc,
        ["Service", "URL", "Purpose"],
        [
            ["API + Swagger UI", "http://localhost:8000/docs", "FastAPI REST API interactive documentation"],
            ["Frontend Dashboard", "http://localhost:3005", "Vanilla JS/CSS research dashboard"],
            ["Grafana Dashboards", "http://localhost:3002", "Operational monitoring and alerting dashboards"],
            ["MLflow Tracking", "http://localhost:5001", "Model registry and experiment tracking UI"],
            ["MinIO Console", "http://localhost:9001", "S3-compatible artifact and report storage console"],
            ["Flower Worker Monitor", "http://localhost:5555", "Celery worker and task queue monitoring"],
            ["Prometheus Metrics", "http://localhost:9090", "Raw metric scraper and query interface"],
        ],
    )

    doc.add_paragraph()
    doc.add_paragraph()
    end_p = doc.add_paragraph()
    end_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = end_p.add_run("— End of Report —")
    _font(r, BODY_PT, italic=True, color=GREY)


# ══════════════════════════════════════════════════════════════════════════════
# Main builder
# ══════════════════════════════════════════════════════════════════════════════

def build() -> Path:
    doc = Document()
    _set_margins(doc)

    # Set Normal style document-wide to Times New Roman 12 pt
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = BODY_PT

    _cover(doc)
    _toc(doc)
    _ch1(doc)
    _ch2(doc)
    _ch3(doc)
    _ch4(doc)
    _ch5(doc)
    _ch6(doc)
    _ch7(doc)
    _ch8(doc)
    _ch9(doc)
    _ch10(doc)
    _ch11(doc)

    out_dir = Path(__file__).parent.parent / "reports"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / "StockAI_Project_Report_20260519.docx"
    try:
        doc.save(str(out_path))
        return out_path
    except PermissionError:
        fallback = out_dir / (
            f"StockAI_Project_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
        )
        doc.save(str(fallback))
        return fallback


if __name__ == "__main__":
    print("[info] Building StockAI Enterprise Project Report …")
    path = build()
    print(f"[done] Saved to: {path}")
