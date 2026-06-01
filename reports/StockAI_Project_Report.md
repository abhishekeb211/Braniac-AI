# StockAI Professional Project Report

Report date: 19 May 2026  
Classification: Internal - Not for Public Distribution  
Audience: Engineering Leadership, Platform Operations, Product Governance  
Scope: Internal Market Research Platform - Sandbox Mode

StockAI does not guarantee profits, does not provide personalized investment advice, and does not execute live trades. All outputs are research signals, setup candidates, watchlist entries, paper-trading simulations, and backtested research artifacts intended for human review only.

## Documentation Branch Reference

This report consolidates the active README and documentation branch into a single professional, evidence-backed report. Long-form source documents remain canonical; this report keeps only short data and chapter-level conclusions.

| Source branch | Primary files | Report usage |
|---|---|---|
| Root overview | `README.md` | Product boundary, workflow, quick-start services, API summary, schedules, market coverage |
| Architecture package | `docs/ARCHITECTURE_SYSTEM_DESIGN.md`, `docs/PROCESS_FLOWS.md`, `docs/ARCHITECTURE_TRACEABILITY.md` | Runtime topology, modules, process flows, current-state gaps |
| Feature documentation | `docs/features/01_INFRASTRUCTURE.md` through `25_TRAINING_CACHE.md` | Feature coverage matrix and implementation depth |
| Phase history | `docs/phases/*.md` | Completed build phases and Phase 47-50 expansion notes |
| Operational evidence | `docs/PLATFORM_AUDIT_LOG.md`, `docs/MAINTENANCE_MANUAL.md` | Audit metrics, health checks, backup/DR evidence |
| Governance process | `docs/PROJECT_PROCESS.md`, `docs/ENTERPRISE_DOCUMENTATION_BASELINE.md` | Definition of done, gate scopes, documentation lifecycle |
| Implementation inventory | `docs/PROJECT_DIRECTORY_MAP.md`, source tree | Module/file traceability and implementation anchors |
| Verification references | `docs/FRONTEND_E2E_TEST_LOG.md`, model/pattern verification plans, tests | Validation posture and residual risk framing |

## Chapter 1 - Executive Summary

StockAI is an internal market research and technical-analysis platform for India equities, US equities, indices, and cryptocurrency assets. It supports research signals, setup candidates, watchlists, backtested setups, paper-trading simulation, daily reports, monitoring, backup, and disaster-recovery workflows.

The platform remains intentionally sandboxed. Real-money execution and auto-order placement are hard-gated through runtime validation in `config/settings.py`; the current implementation is not a brokerage terminal and does not submit real orders.

### 1.1 What the Project Is

StockAI is a research operating system for repeatable, audit-backed market analysis. It unifies ingestion, data quality, feature generation, pattern detection, setup scoring, backtesting, model ranking, explainable signal construction, simulation execution, and reporting into a single architecture so analysis quality does not depend on manual analyst steps.

In practical terms, the platform is designed to convert noisy, multi-market raw data into structured research artifacts that are reviewable and reproducible. Every stage writes persistent outputs and audit metadata that can be traced to source modules, schedules, and decision rules. This design removes ambiguity around where an insight came from, when it was generated, and which controls were active.

The current runtime posture is research-first by policy and by implementation. Safety controls in configuration and process gates are intentionally strict so the platform remains a decision-support system for human analysts, not an autonomous brokerage terminal.

### 1.2 Why the Project Exists

The project was built to address a recurring engineering and research problem: market analysis workflows were fragmented across scripts, notebooks, and disconnected tools, which made outputs hard to validate, hard to compare, and difficult to govern. Without a unified pipeline, teams could generate signals, but they could not consistently prove data lineage, quality-state dependencies, or decision rationale.

StockAI solves that by enforcing a single orchestrated lifecycle from data capture through signal/report publication. The architecture prioritizes deterministic processing, idempotent reruns, explicit quality gates, and explainable outputs over ad-hoc speed. This enables leadership and operations teams to evaluate system behavior with evidence rather than informal assumptions.

A second rationale is risk containment. The platform deliberately separates research generation from trade execution and blocks real-money pathways by default. This allows the team to accelerate analytics capability, model experimentation, and process maturity while maintaining a fail-closed operating boundary.

### 1.3 Primary Outcomes and User Workloads

The intended users are engineering, research, and platform-operations stakeholders who require technical depth and operational accountability. The core workloads include: ingest and validate multi-market data, build and verify features, generate explainable signals, evaluate setups with backtesting, run paper-trading simulations, and publish auditable daily reports.

From a governance perspective, the project also supports release gates, health checks, backup/restore exercises, and documentation traceability. This means the platform is not only a signal engine; it is also a control surface for reliability, reproducibility, and compliance-aligned engineering practice.

### 1.4 Architecture-First Design Principles

| Principle | Why it exists | Practical implementation |
|---|---|---|
| Safety before automation | Prevent accidental transition into live execution | Hard-blocked real-money flags, kill-switch defaults, explicit environment confirmation |
| Deterministic pipeline | Ensure reproducible output across reruns | Scheduled orchestration, idempotent processing, persisted stage artifacts |
| Explainability over opaque scoring | Keep human review meaningful | Evidence-backed signal construction and rejection-reason contracts |
| Quality-gated progression | Avoid propagating bad data into models/signals | OHLCV validation, compliance checks, stale/incomplete data blocking |
| Observability and auditability | Enable operational accountability | Prometheus metrics, audit logs, health endpoints, report metadata lineage |

| Metric | Value | Status |
|---|---:|---|
| Registered assets | 35 | Operational |
| Historical price bars | 27,313 daily OHLCV bars | Operational |
| Historical depth | 1,095 calendar days | Operational |
| E2E signal latency - TCS | 530 ms | Within 2 s SLA |
| E2E signal latency - AAPL | 480 ms | Within 2 s SLA |
| Database query latency | 78 ms | Healthy |
| Redis cache latency | 4 ms | Healthy |
| ML signal confidence sample | 0.765 | Operational |
| Documentation metadata coverage | 142 / 142 files | 100% compliant |
| Real-money trading | Disabled | Enforced |

Evidence note: quantitative values are the latest validated audit snapshot from `2026-05-11` in `docs/PLATFORM_AUDIT_LOG.md`. They are operational sandbox metrics, not live brokerage or profit-performance claims.

## Chapter 2 - Platform Overview and Product Boundary

StockAI is an internal research platform, not a brokerage terminal or advisory product. The README, architecture package, and project process all preserve the same safety boundary.

### 2.1 Product Boundary and Non-Goals

The platform boundary is intentionally narrow: StockAI produces research intelligence, not trade execution. It is engineered to support human decision quality by providing ranked setups, explainable signals, and simulation evidence. It does not attempt to substitute licensed broker infrastructure, regulated execution controls, or personalized advisory workflows.

This distinction is architectural, not only documentary. Service interfaces, configuration validators, and process gates are designed so research outputs can be generated continuously while execution pathways remain disabled unless multiple explicit, high-friction controls are changed.

### 2.2 Core User Workflow Model

The operating model is a pipeline of accountable handoffs rather than isolated tools. Data ingestion and validation establish trusted input state; feature and pattern layers construct machine-consumable context; setup and backtest layers evaluate hypothesis quality; signal fusion and explanation layers produce actionable-but-nonbinding research outputs; reporting and monitoring layers provide operational visibility.

The same model supports both scheduled automation and on-demand workflow entry points. Teams can run daily cycles at scale while still drilling into symbol-level diagnostics, quality states, and evidence trails during investigations.

### 2.3 Why Sandbox Mode Is Kept as Default

Sandbox mode allows rapid iteration on research logic without introducing live execution risk. It enables the team to improve model governance, data quality controls, and observability before adding any production brokerage boundary design. The platform therefore optimizes for learning velocity and technical correctness while preserving a strict safety posture.

| Current capability | Boundary |
|---|---|
| Research signals and setup candidates | Human review only |
| Paper-trading simulation | Enabled with low-risk controls |
| Backtesting and walk-forward validation | Historical analysis only |
| Daily intelligence reports | Internal use |
| Real-money order routing | Disabled by safety gates |
| Personalized financial advice | Out of scope |
| Exchange/news data redistribution | Out of scope unless licensed |

| Safety setting | Current state | Enforcement |
|---|---|---|
| `ENABLE_REAL_MONEY_TRADING` | `false` | Hard-blocked |
| `ENABLE_AUTO_ORDER` | `false` | Hard-blocked |
| `ENABLE_LIVE_TRADING` | `false` default | Fail-closed |
| `LIVE_TRADING_KILL_SWITCH` | `true` | Must be disabled before live trading |
| `LIVE_TRADING_ENVIRONMENT_CONFIRMED` | `false` | Explicit confirmation required |
| `LIVE_BROKER_ADAPTER` | `none` | No live broker adapter connected |
| `ENABLE_PAPER_TRADING` | `true` | Simulation only |

## Chapter 3 - System Architecture

StockAI runs as a containerized service stack with public/private network separation. The frontend dashboard and FastAPI service are externally reachable in local development; PostgreSQL/TimescaleDB, Redis, MinIO, MLflow, and workers operate behind the private service boundary.

### 3.1 End-to-End Data and Signal Lifecycle

The architecture is designed as a staged lifecycle that converts raw external market inputs into explainable research outputs with explicit quality and governance checks. Each stage has a bounded responsibility, persistent outputs, and failure semantics that prevent silent propagation of invalid state.

| Lifecycle stage | Core responsibilities | Persistence and control points |
|---|---|---|
| Ingestion and source routing | Resolve symbols, enforce license/compliance mode, call provider clients with fallback routing | Source attempts and ingest outcomes are auditable; unsupported paths are blocked |
| Data quality and normalization | Validate OHLCV integrity, freshness, and corporate action adjustments | Quality status can block downstream setup/signal/paper-trade paths |
| Feature and pattern construction | Build indicators, derived features, and pattern events from validated bars | Feature/pattern artifacts are persisted and reused for deterministic reruns |
| Setup and backtest evaluation | Score checklist conditions, validate risk-reward structure, run walk-forward tests | Promotion and confidence logic uses historical evidence, not raw heuristics |
| Signal fusion and explanation | Combine technical, sentiment, and performance signals into explainable recommendations | Rejection reasons and evidence are recorded for human review |
| Reporting and operational feedback | Publish reports, dashboards, audits, and health metrics | Monitoring, backup, and DR pipelines close the control loop |

This lifecycle is the reason the platform can support high-frequency operational checks without sacrificing research traceability. If a stage is stale, incomplete, or policy-blocked, the system fails closed and surfaces state instead of emitting misleading confidence.

### 3.2 Runtime Topology and Network Segmentation

The deployment model uses explicit network isolation to separate externally reachable surfaces from internal stateful infrastructure. API and frontend are the only intended public entry points in local operations; storage, queueing, tracking, and worker services remain private.

This topology minimizes accidental exposure of privileged backplane components such as database, broker/cache, artifacts, and task orchestration state. It also makes operational behavior easier to reason about: public traffic enters through controlled gateways, while internal services communicate on private Docker networks.

### 3.3 Service Integration Contracts

Services interact through typed contracts and persisted state boundaries, not implicit in-memory coupling. The API layer exposes orchestration endpoints; worker tasks execute long-running and scheduled operations; model/reporting modules consume validated data products; monitoring surfaces reflect current runtime and queue conditions.

Integration contracts are reinforced by schema-constrained settings, API route boundaries, and task schedules. This design allows teams to evolve optional adapters (forecasting, TA libraries, visualization backends) in fail-closed mode without destabilizing the default runtime path.

![Research dashboard evidence](../results/01_dashboard.png)

Figure 3.1 - Main research dashboard evidence from the `results` screenshot set.

### 3.4 Runtime Services

| Service | Role | Exposure |
|---|---|---|
| `api` | FastAPI app, REST API, Prometheus metrics, auth, orchestration | Public/private, port `8000` |
| `frontend` | Nginx-served vanilla JS/CSS dashboard | Public, port `3005` |
| `postgres` | PostgreSQL + TimescaleDB for relational/time-series data | Private |
| `redis` | Celery broker/result backend and task state | Private |
| `minio` | S3-compatible report, backup, and MLflow artifact store | Private, console `9001` |
| `mlflow` | Experiment tracking and model registry | Private |
| `celery-worker` / `celery-beat` | Async execution and scheduled dispatch | Private |
| `flower` | Celery queue monitoring | Public/private, port `5555` |
| `prometheus` / `grafana` | Metrics scrape and dashboard visualization | Local ops ports `9090` / `3002` |

### 3.5 API Surface

| Prefix | Responsibility |
|---|---|
| `/api/v1/assets`, `/api/v1/ingest` | Registry, asset lookup, OHLCV ingestion, backfill, source audit trail |
| `/api/v1/features`, `/api/v1/predictions` | Feature build/history and model prediction reads |
| `/api/v1/reasoning`, `/api/v1/signals` | Decision agent, market-state analysis, explainable signal generation |
| `/api/v1/setups`, `/api/v1/backtest` | Setup listing, promotion workflow, walk-forward backtesting |
| `/api/v1/news`, `/api/v1/sentiment` | News/events, symbol sentiment, market overview |
| `/api/v1/models`, `/api/v1/governance` | Training, registry, lifecycle state, human approval workflow |
| `/api/v1/automation`, `/api/v1/paper-trades`, `/api/v1/alerts` | Simulated bots, paper-trade ledger, alert history |
| `/api/v1/reports`, `/api/v1/audit`, `/api/v1/system` | Report generation, audit reads, health, corporate actions, system info |

### 3.6 Core Module Layers

| Layer | Implementation anchors | Main responsibilities |
|---|---|---|
| Configuration and safety | `config/settings.py` | Environment schema, safety blocks, data-license mode |
| Assets, calendars, sources | `market_ai/data/assets/*`, `market_ai/data/sources/*` | Symbol resolution, exchange calendars, provider fallback |
| Data quality and actions | `market_ai/data/quality/*`, `market_ai/data/actions/*` | OHLCV validation, corporate actions, blocking rules |
| Features and patterns | `market_ai/features/*`, `market_ai/ta/*` | Indicators, derived features, pattern recognition, optional TA adapters |
| Setups, risk, backtesting | `market_ai/strategies/*`, `market_ai/risk/*`, `market_ai/backtesting/*` | Checklist scoring, RRR, cost model, walk-forward validation |
| News, sentiment, signals | `market_ai/news/*`, `market_ai/sentiment/*`, `market_ai/signals/*` | RSS ingestion, sentiment, evidence-backed signal scoring |
| ML and research | `market_ai/models/*`, `market_ai/forecasting/*`, `market_ai/research/*` | Model families, forecasting/research adapters, governance |
| Automation and reporting | `market_ai/automation/*`, `market_ai/reporting/*`, `market_ai/notifications/*` | Simulated bots, daily reports, Telegram/webhook dispatch |
| Monitoring and visualization | `market_ai/monitoring/*`, `market_ai/visualization/*` | Drift checks, Prometheus metrics, optional render backends |

### 3.7 Data and Storage

Data and storage design follows a workload-aware split: relational and time-series entities in PostgreSQL/TimescaleDB, transient orchestration state in Redis, and artifact/report/model payloads in MinIO. This separation preserves analytical query performance while keeping asynchronous execution lightweight and recoverable.

Storage behavior is tightly coupled with lineage and governance needs. Core entities (assets, bars, features, signals, reports, audits) are persisted so each published output can be traced backward to source data, model context, and pipeline state at generation time.

| Store | Data held | Notes |
|---|---|---|
| PostgreSQL/TimescaleDB | Users, assets, OHLCV bars, features, signals, setups, reports, audit logs | Hypertables for OHLCV, indicators, and pattern events |
| Redis | Celery broker/result state and selected task telemetry | Private Docker network |
| MinIO | Reports, backup payloads, MLflow artifacts | S3-compatible local artifact store |
| `stockai_training.db` | Offline model training cache | Audited and repaired by dedicated scripts |
| Optional DuckDB/Parquet adapters | Offline analytical snapshots | Fail-closed unless dependencies are installed and selected |

### 3.8 Celery Schedule Summary

Async execution is schedule-driven and reliability-oriented. Celery beat controls periodic jobs for ingestion, validation, drift detection, backup, retraining, and report generation so platform behavior remains predictable across market windows.

Task orchestration emphasizes idempotent operation and recoverability: reruns are expected, stale state is detectable, and queue-based execution keeps high-latency operations off API request paths. This enables stable user-facing latency while maintaining continuous background processing.

| Schedule key | Frequency | Purpose |
|---|---|---|
| `ingest-us-equities-daily` | Mon-Fri 21:00 UTC | US EOD ingestion after NYSE close |
| `ingest-india-equities-daily` | Mon-Fri 10:30 UTC | India EOD ingestion after NSE close |
| `validate-india-eod-daily` | Mon-Fri 11:30 UTC | Cross-check India EOD data |
| `ingest-crypto-4h` | Every 4 hours | Crypto ingestion |
| `check-feature-drift-daily` | Daily 02:00 UTC | PSI/KL drift checks |
| `database-backup-daily` | Daily 03:00 UTC | Backup TimescaleDB to MinIO |
| `model-retraining-weekly` | Sunday 04:00 UTC | Weekly retraining and HPO |
| `generate-daily-report` | Daily 06:00 UTC | Daily intelligence report generation |

### 3.9 Architecture-Level Security, Compliance, and NFR Posture

Architecture-level security is implemented as layered controls: authenticated API access, private-network-only stateful services, SSRF-aware external content ingestion, data-license mode checks, and immutable audit trails for critical actions. Safety gates for live trading remain fail-closed and require explicit multi-flag confirmation before any execution boundary can be crossed.

From a non-functional perspective, the platform optimizes for consistency, observability, and controlled latency under mixed workloads. The design supports repeatable pipeline execution, stage-level diagnostics, and operational rollback/restore via backup workflows. Performance values in this report should be interpreted as sandbox operational references tied to the latest validated audit snapshot.

| Service | URL | Purpose |
|---|---|---|
| API + Swagger UI | `http://localhost:8000/docs` | FastAPI interactive documentation |
| Frontend Dashboard | `http://localhost:3005` | Research dashboard |
| Grafana | `http://localhost:3002` | Operational dashboards |
| MLflow | `http://localhost:5001` | Model registry and experiment tracking |
| MinIO | `http://localhost:9001` | Artifact and report storage |
| Flower | `http://localhost:5555` | Celery worker monitoring |
| Prometheus | `http://localhost:9090` | Raw metrics query UI |

## Chapter 4 - Implementation Status

The README, feature index, TODO checklist, traceability matrix, and phase documents show complete coverage across the research platform surface. Phase documents remain historical traceability records; active docs and code are the current source of truth.

### 4.1 Implementation Maturity Model

Implementation status is measured as systemized runtime capability, not feature declarations alone. A feature area is considered mature only when it has: explicit module ownership, observable runtime behavior, persistent storage or artifact outputs, and alignment with health or governance checks. This model ensures status claims remain engineering-verifiable.

The current platform posture reflects a layered maturity progression: infrastructure and safety controls establish deterministic foundations; data and quality modules enforce trusted state; analytics and signal modules produce explainable output; operations modules provide observability, backup, and recoverability. The result is a full-stack research platform that can be audited end-to-end.

### 4.2 Traceability and Evidence Discipline

Traceability is enforced through a combination of documentation mapping and implementation anchors. Feature-level claims map to source modules, database entities, and process flows. This reduces documentation drift and allows reviewers to validate capability statements directly against code and runtime artifacts.

Evidence in this chapter is intentionally multimodal: structured matrices provide scope coverage, phase notes preserve expansion context, and UI screenshots confirm that orchestration outcomes are surfaced to end users. Together, they represent implementation depth from backend contract to operator-facing interface.

### 4.3 Feature Coverage Matrix

| # | Feature area | Current implementation summary |
|---:|---|---|
| 01 | Infrastructure & Docker Stack | Containerized microservices stack with public/private network segregation |
| 02 | Environment & Safety Gates | Pydantic-validated configuration with hard-coded trading safety blocks |
| 03 | Authentication & RBAC | JWT authentication with role-based access control |
| 04 | Market Calendar Engine | Holiday-aware scheduling for NSE, BSE, NYSE, NASDAQ |
| 05 | Market Data Ingestion | EOD/backfill ingestion via yfinance, Stooq, exchange reports, CCXT, CoinGecko |
| 06 | Data Quality Engine | Multi-level OHLCV validation with signal and paper-trade blocking |
| 07 | Corporate Actions | Split, bonus, dividend tracking and backward price adjustment |
| 08 | Technical Indicators | SMA, EMA, Bollinger, RSI, MACD, Aroon, Stochastic, OBV, ADX, CCI |
| 09 | Derived Features | Distance-from-MA, spreads, zones, volatility expansion states |
| 10 | Candlestick Patterns | Single, two-candle, and three-candle detection |
| 11 | Chart Patterns | Double Top/Bottom, H&S, flags, triangles, wedges, pennants |
| 12 | Trading Playbooks | 8-point checklist and Power of Stocks-style setup logic |
| 13 | Risk-Reward Engine | Entry, stop, targets, RRR validation, position sizing |
| 14 | Backtesting | Walk-forward validation, cost models, setup promotion rules |
| 15 | News & Events | SSRF-protected RSS ingestion, deduplication, symbol mapping |
| 16 | Sentiment Classifier | FinBERT/rule fallback and event impact classification |
| 17 | Signal Fusion | Weighted technical, sentiment, and backtest scoring |
| 18 | Signal Builder | Explainable evidence trail and rejection reason contract |
| 19 | ML Lifecycle | MLflow tracking, model registry, champion/challenger governance |
| 20 | Paper Trading Bots | Virtual ledger, automation rules, low-risk simulated execution |
| 21 | Daily Reports | Markdown/JSON/HTML intelligence artifacts and metadata |
| 22 | Notifications | Telegram/webhook dispatch with auditability |
| 23 | Frontend Dashboard | Vanilla JS/CSS dashboard with charting and workflow views |
| 24 | Monitoring, Backup & DR | Prometheus, Grafana, backups, restore runbooks |
| 25 | Offline Training Cache | SQLite data vault with audit and repair gates |

### 4.4 Phase 47-50 Expansion Notes

Phase 47-50 entries represent controlled surface expansion rather than architectural reset. The platform extends provider and adapter breadth while preserving fail-closed optionality and default-runtime stability. This is important for long-term maintainability: expansion occurs by contract-safe composition, not by replacing core execution paths.

| Phase | Expansion | Current treatment |
|---|---|---|
| 47 | Multi-source collection and provider catalog | Source routing, fallback metadata, and provider expansion tracked |
| 48 | Storage tier expansion | Optional Parquet/DuckDB snapshots are dependency-gated |
| 49 | TA and backtesting expansion | Optional TA/backtesting adapters are fail-closed and contract-tested |
| 50 | ML patterns and visualization expansion | Optional forecasting, research, and visualization adapters preserve default runtime behavior |

![Asset registry evidence](../results/02_assets.png)

Figure 4.1 - Asset registry and on-demand ingestion evidence.

![Automation and bots evidence](../results/04_automation_bots.png)

Figure 4.2 - Automation and simulated bot management evidence.

![AI alerts evidence](../results/05_ai_alerts.png)

Figure 4.3 - Persisted AI alerts ledger evidence.

![Paper trading evidence](../results/06_paper_trades.png)

Figure 4.4 - Paper-trading and low-risk guard evidence.

## Chapter 5 - Operational Health and Audit

The latest validated platform evidence window is `2026-05-11`. The audit classified the system as an operational sandbox. Newer metrics should be published only after a fresh gate/audit capture.

### 5.1 Operational Health Philosophy

Operational health in StockAI is defined as controlled correctness under routine and stress-like workloads, not only service availability. A healthy state requires acceptable latency, intact safety controls, queue stability, reproducible report generation, and no unresolved gate failures in quality or governance checks.

Audit framing therefore combines direct metrics with contextual interpretation. Raw values alone are insufficient unless accompanied by workload meaning, dependency state, and boundary compliance status. This chapter preserves that interpretation layer to keep metric consumption technically accurate.

### 5.2 Audit Method and Interpretation Boundaries

Audit snapshots are point-in-time validations from sandbox infrastructure and should be treated as operational evidence, not forward guarantees. Metrics in this chapter reflect measured behavior at capture time and are expected to be refreshed after major dependency changes, schedule adjustments, or release gate updates.

A key interpretation rule is separation of platform health from environment anomalies. For example, external Docker engine instability or missing exchange credentials can be logged as expected environmental constraints while core research-path health remains valid when gates and core services pass.

### 5.3 Audit Overview

| Audit item | Evidence |
|---|---|
| Audit timestamp | `2026-05-11 16:55:00 UTC` |
| Overall status | Passed - Operational Sandbox |
| Registered assets | 35 assets across US/India equities, crypto, and indices |
| Ingested price bars | 27,313 daily OHLCV rows |
| Historical depth | 1,095 calendar days |
| Celery backlog | `0` at audit time |
| Active ML signal sample | Signal ID `60`, confidence `0.765`, `INDIA_EQ_TCS` |

### 5.4 Latency Benchmarks

| Component | Measurement | Status |
|---|---:|---|
| PostgreSQL / TimescaleDB | 78 ms | Healthy |
| Redis cache | 4 ms | Healthy |
| MinIO storage | 150 ms | Healthy |
| MLflow registry | 20 ms | Healthy |
| Signal engine - TCS | 530 ms | Optimal |
| Signal engine - AAPL | 480 ms | Optimal |

### 5.5 Working Components and Expected Warnings

Expected warnings are tracked as residual risk metadata, not silently ignored noise. This allows teams to differentiate true regressions from known sandbox constraints and to prioritize remediation without compromising the validity of core operational conclusions.

| Category | Current evidence | Treatment |
|---|---|---|
| TimescaleDB storage | Hypertable rows and audit logging operational | Healthy |
| Signal pipeline | Technical indicators and pipeline builder executed for TCS sample | Healthy |
| REST gateway | Deep health endpoint returned healthy schema | Healthy |
| Worker mesh | Celery worker and beat registered and active | Healthy |
| Core gates | Config safety, cache repair/audit, Ruff checks passed | Healthy |
| Exchange keys | Angel/Zerodha credentials unconfigured | Expected sandbox warning |
| Pytest warning leakage | Isolated mock cleanup warning in large sequential sweeps | Non-blocking residual risk |

![System health evidence](../results/08_system.png)

Figure 5.1 - System health dashboard evidence.

| Evidence source | Location | Data provided |
|---|---|---|
| Project health gate | `scripts/project_health.py` | Gate behavior and release checks |
| Platform audit snapshot | `docs/PLATFORM_AUDIT_LOG.md` | Validated asset, latency, and health metrics |
| Safety enforcement | `config/settings.py` | Runtime guard flags |
| Database schema | `market_ai/db/models.py` | Signals, reports, audit logs, paper trades |

## Chapter 6 - Security and Safety Posture

The current system is research-first and fail-closed. Real-money trading requires multiple explicit configuration changes, a broker adapter, and disabled kill switch state. By default, the environment remains in paper-trading and read-only brokerage mode.

### 6.1 Security Architecture Principles

Security posture is implemented as layered boundary control. Identity and authorization protect API surfaces, network segmentation protects stateful infrastructure, SSRF and data-license controls protect ingestion paths, and audit logging protects governance integrity. No single control is assumed sufficient; defense is built through composable barriers.

The platform intentionally favors deny-by-default semantics for execution-sensitive operations. This design reduces accidental privilege escalation and ensures that safety state is explicit, observable, and auditable at runtime.

### 6.2 Safety Enforcement Path for Trading Controls

Trading safety controls are enforced through configuration validators and runtime kill-switch state rather than process convention. Real-money and auto-order flags remain hard-blocked unless explicit, multi-condition override paths are satisfied. In current scope, these conditions are intentionally unmet.

This enforcement path is central to product boundary integrity: research outputs can be generated, evaluated, and simulated continuously while execution remains disabled. As a result, experimentation velocity and safety guarantees are not in conflict.

### 6.3 Governance and Release-Gate Integration

Security and safety controls are integrated with project health gates so compliance posture is re-validated on each quality run. The same process that checks linting and tests also verifies configuration safety and training-cache integrity. This prevents drift between documented policy and executable release criteria.

| Control area | Implementation summary |
|---|---|
| Auth and RBAC | JWT authentication, role/scopes, protected routers in production-like environments |
| Network security | Public frontend/API only; database/cache/artifact services stay private |
| Audit logging | Login, data-source, signal, model, and governance activities are recorded |
| SSRF protection | News/RSS fetches use protected fetch logic and domain allowlists |
| Data license mode | Internal mode blocks unsupported intraday redistribution patterns |
| Trading safety | Real-money and auto-order flags are hard-blocked unless multiple conditions change |
| Human review | Model promotion and governed workflow changes require approval paths |

### 6.4 Project Process and Gates

| Gate scope | Command | Purpose |
|---|---|---|
| Quick | `python scripts/project_health.py --scope quick` | Ruff, unit tests, config safety, cache repair, cache audit |
| Full | `python scripts/project_health.py --scope full` | Quick checks plus Docker integration tests |
| Report only | `python scripts/project_health.py --scope quick --no-fix` | Non-mutating visibility into repairable cache issues |
| Automation | `python scripts/project_health.py --scope quick --json` | Machine-readable gate output |

Definition of done requires the quick gate, relevant tests, intact safety gates, training-cache audit, and documentation updates when workflows or APIs change.

## Chapter 7 - Data Ingestion and Coverage

StockAI covers a curated 35-asset research universe and routes ingestion through licensed/EOD-friendly providers and fallback clients.

### 7.1 Ingestion Architecture Principles

Data ingestion is designed as a policy-aware orchestration layer rather than a simple fetch routine. Symbol resolution, market-calendar constraints, provider routing, and compliance checks are evaluated before data is accepted into downstream workflows. This prevents structurally invalid or policy-incompatible inputs from entering feature, signal, or simulation paths.

The ingestion pipeline also emphasizes deterministic replayability. Source-attempt metadata and quality-state outcomes are persisted so reruns can be audited and compared. This is critical for diagnosing deviations in model inputs and for explaining why a specific signal sequence was emitted on a given date.

### 7.2 Coverage Strategy and Source Diversity

Coverage breadth is intentionally balanced against data quality enforceability. The platform includes a representative multi-asset universe to support cross-market research while preserving strict quality gates and fallback routing behavior. Source diversity is used for resilience, but acceptance remains quality-gated rather than source-trust based.

### 7.3 Market Coverage

| Asset group | Count | Symbols or examples |
|---|---:|---|
| US equities and ETFs | 9 | AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA, SPY, QQQ |
| Indian equities | 10 | RELIANCE, TCS, INFY, HDFCBANK, ICICIBANK, SBIN, LT, BHARTIARTL, AXISBANK, ITC |
| Indian indices | 3 | NIFTY 50, NIFTY BANK, SENSEX |
| Global indices | 5 | S&P 500, Nikkei 225, FTSE 100, DAX, Hang Seng |
| Crypto | 8 | BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT, XRP/USDT, ADA/USDT, DOGE/USDT, MATIC/USDT |

### 7.4 Source Providers and Schedule

| Market | Primary sources | Frequency |
|---|---|---|
| US equities | yfinance, Stooq, Alpha Vantage | Daily after US close |
| India equities | yfinance, BSE Bhavcopy, NSE reports, Angel, Zerodha | Daily after NSE close |
| Cryptocurrency | CCXT, CoinGecko | Every 4 hours |
| Global indices | yfinance | Daily |
| Corporate actions | Exchange feeds / action trackers | Daily validation |
| News and events | SSRF-protected RSS | Periodic |

Important implementation note: `yfinance` remains pinned to `>=0.2.40`, and the client must rely on its native `curl_cffi` browser-impersonating engine rather than a standard `requests.Session`.

### 7.5 Ingestion Reliability and Failure Semantics

Failure semantics are explicit: unsupported symbols return errors, blocked compliance paths are denied by policy, empty provider payloads are recorded as attempted-but-insufficient, and stale/incomplete OHLCV states can block downstream workflows. This design avoids false-positive success states and improves trust in generated research outputs.

### 7.6 Data Quality Flow

| Stage | Stored output | Failure behavior |
|---|---|---|
| Asset resolution | Internal asset symbol | Unsupported symbols return errors |
| License/compliance check | Allowed provider/timeframe decision | Internal mode blocks unsupported intraday paths |
| Provider routing | Source-attempt trail | Empty provider results are recorded, not treated as clean |
| OHLCV validation | `data_quality_checks` | Failed/stale/incomplete data can block signals and paper trades |
| Corporate actions | Adjusted OHLCV and audit history | Pending adjustments surface in quality state |

## Chapter 8 - Machine Learning and Model Governance

StockAI supports tree, neural, sequence, and ensemble model families. Training and promotion workflows are tracked through MLflow and human approval.

### 8.1 Governance-First ML Operating Model

The ML stack is designed to optimize governed decision support, not unconstrained model experimentation. Training, registry updates, and model lifecycle transitions are integrated with approval workflows and audit traces so model state changes remain reviewable and reversible.

Model performance is interpreted in operational context. Confidence values and ranking outputs are consumed as research evidence alongside data quality state, risk filters, and setup history rather than as standalone execution triggers.

![Model governance evidence](../results/03_models.png)

Figure 8.1 - Model registry and orchestration evidence.

| Model family | Purpose |
|---|---|
| LightGBM, CatBoost, XGBoost | Gradient boosting classifiers and regressors |
| Random Forest | Baseline ensemble comparator |
| ANN, CNN, LSTM, Transformer | Neural and sequence modeling |
| CNN-BiLSTM and Stacking | Advanced ensemble and temporal models |

### 8.2 ML Lifecycle and Optional Adapters

| Capability | Implementation |
|---|---|
| Scheduled retraining | Weekly Sunday 04:00 UTC through worker tasks |
| Experiment tracking | MLflow metrics, artifacts, and model registry records |
| Governance | Human approval before promotion and champion/challenger state changes |
| Drift monitoring | Daily PSI/KL drift checks and audit events |
| Training cache | Offline SQLite vault validated before training |
| TA adapters | Optional TA-Lib, pandas_ta, pandas_ta_classic registry |
| Forecasting adapters | Optional statsmodels, Prophet, tsfresh adapters |
| Research adapters | Optional mlfinlab and pycaret experiment adapters |
| Visualization adapters | Optional Plotly, Bokeh, Dash, Streamlit, Panel backends |

Optional adapter families are fail-closed: missing dependencies do not break the default runtime, and callers must opt in to non-default backends.

### 8.3 Lifecycle Integrity and Drift Discipline

Lifecycle integrity is maintained through scheduled retraining, drift checks, and controlled promotion. The architecture expects model quality to evolve with market regime shifts and therefore enforces periodic reevaluation instead of static model assumptions. Drift detection and human governance checkpoints together reduce silent performance decay risk.

## Chapter 9 - Enterprise Documentation, Frontend, and Reporting

The documentation refresh normalized metadata across all scoped Markdown files and established canonical sources for architecture, process, audit evidence, maintenance, product scope, and feature references.

### 9.1 Documentation as an Engineering Control Surface

Documentation in this project is treated as executable governance context, not passive reference material. Canonical-source mapping, metadata normalization, and traceability discipline are used to keep implementation claims aligned with runtime behavior and release gates.

This approach reduces ambiguity during audits, onboarding, and incident analysis. When architectural or operational assertions are reviewed, teams can map statements directly to source documents and implementation anchors without relying on tribal knowledge.

![AI reports evidence](../results/07_ai_reports.png)

Figure 9.1 - Report browser and preview evidence.

### 9.2 Frontend Dashboard Branch

| View or surface | Purpose |
|---|---|
| Dashboard | Research chart, market pulse, technical summary, sentiment |
| Assets | Registry, asset lookup, on-demand ingestion |
| Models | Model registry and training orchestration |
| Automation & Bots | Simulated strategy controls and low-risk bot management |
| AI Alerts | Persisted signal/alert ledger |
| Paper Trades | Virtual trade tracker, PnL cards, risk controls |
| AI Reports | Historical reports and inline preview/export |
| System | Deep health, safety state, governance console |

### 9.3 Reporting Dimensions

| Reporting dimension | Short data included |
|---|---|
| Asset coverage | Monitored count and freshness |
| Data quality | Failed and warning counts |
| Research setups | Active setup watchlist summary |
| Signals | BUY, SELL, HOLD, AVOID distribution |
| Paper trading | Open/closed count, win rate, cumulative PnL |
| Model drift | Recent drift audit events |
| Bot activity | Open/close/order audit events |

### 9.4 Canonical Source Map

| Domain | Canonical source |
|---|---|
| Architecture and system design | `docs/ARCHITECTURE_SYSTEM_DESIGN.md` |
| End-to-end process flows | `docs/PROCESS_FLOWS.md` |
| Documentation/code traceability | `docs/ARCHITECTURE_TRACEABILITY.md` |
| Operational health evidence | `docs/PLATFORM_AUDIT_LOG.md` |
| Process and release governance | `docs/PROJECT_PROCESS.md` |
| Full implementation checklist | `docs/TODO_CHECKLIST.md` |
| Feature reference index | `docs/features/FEATURE_INDEX.md` |
| File inventory | `docs/PROJECT_DIRECTORY_MAP.md` |

Documentation lifecycle policy: active docs must change with behavior, claims must map to code or evidence, historical phase docs remain traceability records, and status reports should be refreshed on a regular cadence.

### 9.5 Reporting Surface as Operational Feedback

Reporting is the user-facing projection of pipeline health and research outcomes. Dashboard and report surfaces are intended to compress high-dimensional system state into reviewable, decision-ready summaries while preserving drill-down paths to evidence and audit context.

### 9.6 Results PNG Evidence and Descriptions

The following evidence bundle consolidates the full `results/` PNG set used across this report so reviewers can quickly validate major platform surfaces in one place.

![Results 01 dashboard](../results/01_dashboard.png)

Figure 9.2 - Main dashboard showing market pulse, chart workspace, and top-level research controls.

![Results 02 assets](../results/02_assets.png)

Figure 9.3 - Asset registry and ingestion panel demonstrating coverage lookup and symbol onboarding workflow.

![Results 03 models](../results/03_models.png)

Figure 9.4 - Model registry and orchestration screen illustrating model family governance and lifecycle controls.

![Results 04 automation](../results/04_automation_bots.png)

Figure 9.5 - Automation and bot management surface for simulated strategy controls and execution guardrails.

![Results 05 alerts](../results/05_ai_alerts.png)

Figure 9.6 - AI alerts ledger showing persisted signal events and operator-facing alert history.

![Results 06 paper trades](../results/06_paper_trades.png)

Figure 9.7 - Paper-trading tracker with open/closed trade state, PnL indicators, and low-risk controls.

![Results 07 reports](../results/07_ai_reports.png)

Figure 9.8 - AI report browser and preview interface for historical report navigation and export.

![Results 08 system](../results/08_system.png)

Figure 9.9 - System health and operations view covering service readiness, safety state, and diagnostics.

## Chapter 10 - Known Issues, Gaps, and Risk Register

The current implementation is intentionally scoped to research and paper trading. Future trading terminal features remain documented as gaps unless implemented and safety-reviewed.

### 10.1 Risk Classification Method

The risk register distinguishes between architectural gaps, environment-level constraints, and expected sandbox limitations. This prevents over-escalation of known non-production constraints while ensuring true design or reliability risks are visible to engineering governance.

Each item is tracked with severity and treatment intent, allowing roadmap planning to focus on impact-bearing gaps first (for example CI/CD maturity and live data/streaming architecture) while preserving transparency on low-severity operational friction.

| Area | Current state | Treatment |
|---|---|---|
| Real order placement | Hard-blocked by settings and product boundary | Future gap requiring broker OMS and compliance controls |
| Live market depth/options chain | Not implemented as production services | Requires licensed realtime feeds and schemas |
| Mobile and desktop apps | Static web dashboard only | Future client scope |
| Advanced order types | Paper-trading simulation only | Requires broker-specific adapters |
| Community and multi-device sync | Not present | Outside current MVP |
| Realtime streaming prices | API pull and polling patterns | Requires licensed streaming, websocket contract, replay/backpressure design |
| Production CI/CD | Local-first gate only | Add before production deployment |
| Observability maturity | Prometheus/Grafana basics exist | Alert routing, SLOs, incident automation remain partial |

| Issue | Severity | Status |
|---|---|---|
| yfinance scraper protection | Medium | Resolved with version pin and native session behavior |
| Training cache duplicate buckets | Low | Managed by repair gate |
| Docker Desktop intermittent inspect/pull errors | Low | Environment-level retry/monitoring |
| Pytest mock warning leakage | Low | Non-blocking in isolated runs |
| Exchange API keys not configured | Low | Expected for sandbox scope |
| Audit snapshot age | Low | Refresh after next full gate |
| No remote CI/CD pipeline | Medium | By design for MVP local-first gate |

## Chapter 11 - 30 / 60 / 90 Day Recommendations

The recommendation roadmap is structured as capability sequencing: stabilize and refresh evidence first, consolidate architecture and analytics maturity second, then scale operational automation and deployment readiness. This sequencing preserves safety posture while increasing delivery velocity.

| Window | Recommendations |
|---|---|
| 30 days | Run a fresh full health gate; publish updated audit metrics; validate broken links; add documentation freshness checks; keep report evidence dated |
| 60 days | Consolidate overlapping architecture narratives; aggregate phase release notes into a changelog; expand paper-trading analytics; add champion/challenger model endpoint |
| 90 days | Automate weekly report generation; add CI/CD; formalize SLO/alert routing; design future live-broker adapter boundary while preserving safety locks; expand asset coverage with throughput validation |

End of report.
