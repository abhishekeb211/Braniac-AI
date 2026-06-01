# StockAI Architecture Traceability Matrix

Status: documentation and implementation traceability package  
Last validated from repository inspection: 2026-05-20

## Source Inventory

Documentation inputs reviewed for this package:

- Root overview: `README.md`
- Project process and operations: `docs/PROJECT_PROCESS.md`, `docs/MAINTENANCE_MANUAL.md`, `docs/PLATFORM_AUDIT_LOG.md`
- Main spec and roadmap: `docs/FULL_TRADING_PLATFORM_SPECIFICATION.md`, `docs/TODO_CHECKLIST.md`
- Feature docs: `docs/features/01_INFRASTRUCTURE.md` through `docs/features/25_TRAINING_CACHE.md`
- Phase docs: `docs/phases/phase_01...md` through `docs/phases/phase_50...md` (including Phase 47 multi-source expansion, Phase 48 storage tier, Phase 49 TA and backtesting expansion, Phase 50 ML patterns and visualization)
- Verification docs: `docs/ml_model_verification_plan.md`, `docs/pattern_recognition_verification_plan.md`, `docs/FRONTEND_E2E_TEST_LOG.md`
- Technical references: `docs/stage_10_13_reference.md`, `docs/stage_14_reference.md`
- Existing architecture images: `architecture_diagram.png`, `architecture 2.png`

Implementation inputs reviewed:

- Runtime: `docker-compose.yml`, `Dockerfile`, `Dockerfile.worker`, `services/frontend/nginx.conf`
- API: `services/api/main.py`, `services/api/routers/*`
- Workers: `services/worker/celery_app.py`, `services/worker/tasks/*`
- Database: `market_ai/db/models.py`, `alembic/versions/*`
- Core packages: `market_ai/*`, `config/settings.py`
- Frontend: `services/frontend/index.html`, `services/frontend/app.js`, `services/frontend/style.css`
- Monitoring: `monitoring/prometheus.yml`, `monitoring/grafana/provisioning/*`
- Scripts and tests: `scripts/*`, `tests/unit/*`, `tests/integration/*`, `tests/integration_live/*`

## Feature Coverage

| Feature doc | Current implementation anchors | Covered in architecture package |
|---|---|---|
| `01_INFRASTRUCTURE.md` | `docker-compose.yml`, Dockerfiles, Nginx configs | Runtime architecture and container diagram |
| `02_ENVIRONMENT_SAFETY_GATES.md` | `config/settings.py`, `.env.example` | System boundary, safety, gap matrix |
| `03_AUTHENTICATION_RBAC.md` | `market_ai/security/auth.py`, `/api/v1/auth`, router dependencies | API surface and security |
| `04_MARKET_CALENDAR.md` | `market_ai/data/assets/exchange_calendar.py`, timezone normalizer | Core modules and ingestion/data quality flow |
| `05_DATA_INGESTION.md` | source router, ingest router, ingestion worker tasks | Market data ingestion flow |
| `06_DATA_QUALITY.md` | `market_ai/data/quality/*`, data quality checks table | Data quality flow and storage design |
| `07_CORPORATE_ACTIONS.md` | action tracker, adjustment engine, system action endpoints | Data quality and corporate actions flow |
| `08_TECHNICAL_INDICATORS.md` | `market_ai/features/technical.py`, indicator modules | Indicators/features flow |
| `09_DERIVED_FEATURES.md` | `feature_builder.py`, `feature_precalculator.py`, `features` table | Indicators/features flow and storage design |
| `10_CANDLESTICK_PATTERNS.md` | candlestick detector modules | Indicators/features/patterns flow |
| `11_CHART_PATTERNS.md` | swing, continuation, reversal, advanced pattern modules | Indicators/features/patterns flow |
| `12_TRADING_PLAYBOOKS.md` | `SetupEngine`, playbooks, setup validator | Setup, risk-reward, backtesting flow |
| `13_RISK_REWARD.md` | risk manager, profile engine, setup validator | Setup and paper-trading safety flows |
| `14_BACKTESTING.md` | setup tester, walk-forward engine, costs | Backtesting flow |
| `15_NEWS_EVENTS.md` | news processor, ingest news task, SSRF security | News and sentiment flow |
| `16_SENTIMENT_CLASSIFIER.md` | FinBERT analyser and classifier modules | News and sentiment flow |
| `17_SIGNAL_FUSION.md` | `SignalScoreEngine` | Signal generation flow |
| `18_SIGNAL_BUILDER.md` | `SignalBuilder`, signal contract, rejection rules | Signal generation flow |
| `19_ML_LIFECYCLE.md` | model modules, model router, training task, MLflow service | ML training and governance flow |
| `20_PAPER_TRADING_BOTS.md` | automation router, bot engine, paper trades router, auto trader task | Paper trading and automation flow |
| `21_REPORTS.md` | report generators, report router, MinIO config | Reports and notifications flow |
| `22_NOTIFICATIONS.md` | notifier module, Telegram/webhook settings | Reports and notifications flow |
| `23_FRONTEND_DASHBOARD.md` | static frontend files, Nginx reverse proxy | Frontend design and container diagram |
| `24_MONITORING_BACKUP_DR.md` | Prometheus, Grafana, system health, backup/restore scripts | Monitoring, backup, and DR flow |
| `25_TRAINING_CACHE.md` | training store/audit/repair modules, SQLite cache, scripts | ML training flow and storage design |

## Implementation Surface Matrix

| Surface | Current source of truth | Architecture coverage |
|---|---|---|
| Docker services | `docker-compose.yml` | `ARCHITECTURE_SYSTEM_DESIGN.md`, container diagram |
| API routers | `services/api/main.py`, `services/api/routers/*` | API surface section |
| Celery schedules | `services/worker/celery_app.py` | Background processing section |
| DB tables | `market_ai/db/models.py`, Alembic revisions | Data and storage design, storage diagram |
| Frontend views | `services/frontend/index.html`, `services/frontend/app.js` | Frontend design section |
| Safety gates | `config/settings.py`, signal/paper-trade/risk modules | System boundary, security, process flows |
| Monitoring | `services/api/main.py`, `monitoring/prometheus.yml`, Grafana provisioning | Monitoring flow |
| Backup/restore | `scripts/db_backup.py`, `scripts/db_restore.py`, maintenance docs | Monitoring, backup, and DR flow |
| Offline training cache | `stockai_training.db`, training store/audit/repair scripts | Data storage and ML training flow |
| Optional storage adapters | `market_ai/storage/adapters/*` | Data storage design — optional DuckDB and Parquet backends |
| TA engine plugin registry | `market_ai/ta/*` | Indicators/features flow — optional TA-Lib, pandas_ta, pandas_ta_classic adapters |
| Forecasting and feature adapters | `market_ai/forecasting/adapters/*` | ML training flow — optional statsmodels, prophet, and tsfresh adapters |
| ML research profile adapters | `market_ai/research/adapters/*` | ML training and governance flow — optional mlfinlab and pycaret experiments |
| Visualization backend adapters | `market_ai/visualization/adapters/*` | Frontend/report compatibility — optional plotly, bokeh, dash, streamlit, and panel backends |
| Tests and quality gate | `tests/*`, `scripts/project_health.py`, `docs/PROJECT_PROCESS.md` | Local quality gate section |

## Known Documentation Mismatches and Gaps

| Area | Observed mismatch or gap | Treatment in recreated architecture |
|---|---|---|
| Future order placement | The future platform spec includes real order placement and advanced order types; current code hard-blocks real-money trading and auto-order submission | Documented as future gap, not current capability |
| Realtime/live data wording | Some docs use live/realtime language, but current architecture is mostly API pull, scheduled jobs, and paper automation | Described as research/paper-trading current state |
| Full trading terminal scope | Future spec includes options chain, market depth, OI analytics, mobile, desktop, community, and multi-device sync | Listed as future target outside current implementation |
| Observability maturity | Prometheus, Grafana, and deep health exist; production SLOs/alerts are not fully specified | Documented as basic operational monitoring |
| Runtime validation | Static code/config/docs were validated; no full Docker smoke test was required to resolve contradictions | Recorded as static validation depth |
| Optional backend execution | Forecasting, research, and visualization adapter layers are implemented and contract-tested, but optional dependencies are not installed in the base environment | Documented as fail-closed capability with dependency-gated activation |

## Diagrams

| Diagram source | Purpose |
|---|---|
| `docs/diagrams/container_architecture.mmd` | Docker/network/service architecture |
| `docs/diagrams/module_map.mmd` | Code module and subsystem map |
| `docs/diagrams/data_storage_map.mmd` | Database, cache, artifact, and training-cache map |
| `docs/diagrams/end_to_end_process_flows.mmd` | Major process flows from ingestion to reporting and paper trading |
