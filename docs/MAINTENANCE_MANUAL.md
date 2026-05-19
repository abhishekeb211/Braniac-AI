# StockAI Maintenance & Operations Manual

Status: active
Owner: platform operations
Audience: engineering and operations stakeholders
Last reviewed: 2026-05-19
Document class: active

**Version:** 2.0  
**Classification:** Internal Research  
**Product Positioning:** Internal market research and technical-analysis platform. Not a trading bot. Does not guarantee profits. Does not provide personalized investment advice.

---

## 1. System Architecture Overview

StockAI is a containerized microservices platform for internal market research.

| Component | Technology | Port | Network |
|---|---|---|---|
| Frontend Dashboard | Vanilla JS/CSS | 3005 | Public |
| API | FastAPI + SQLAlchemy | 8000 | Public |
| Celery Workers | Celery + Redis | — | Private |
| Celery Beat | Scheduler | — | Private |
| Database | TimescaleDB (PostgreSQL 16) | 5432 | Private |
| Artifact Store | MinIO (S3-compatible) | 9000/9001 | Private |
| Model Tracking | MLflow | 5001 | Private |
| Celery Monitor | Flower | 5555 | Private |
| Metrics | Prometheus | 9090 | Private |
| Dashboards | Grafana | 3002 | Private |

**Only the Frontend and API are exposed externally. All other services are on the private Docker network.**

---

## 2. Core Workflow

```
Market Data → Data Quality → Technical Indicators → Chart/Candlestick Patterns
→ Trading Setup Playbooks → News + Official Events → Backtesting
→ ML Ranking → Explainable Research Signals → Charts + Reports
→ Monitoring + Audit + DR
```

---

## 3. Routine Maintenance Schedule

### Daily Tasks (Automated via Celery Beat)

| Time (UTC) | Task | Celery Task |
|---|---|---|
| 10:30 | India EOD Ingestion | `ingest_indian_equities.run_india_eod_ingest` |
| 11:30 | Data Quality Check | `ingest_indian_equities.run_data_quality_check` |
| 12:00 | Corporate Action Check | `ingest_indian_equities.run_corporate_action_check` |
| 12:30 | Indicator Computation | `training.compute_indicators` |
| 13:00 | Pattern Detection | `training.detect_patterns` |
| 13:30 | Setup Evaluation | `training.evaluate_setups` |
| 14:00 | Signal Generation | `training.generate_signals` |
| 21:00 | US EOD Ingestion | `ingest_us_equities.run_us_eod_ingest` |
| 08:00 | News Ingestion | `maintenance.run_news_ingest` |
| 02:00 | Feature Drift Check | `check_drift.run_drift_check` |
| 03:00 | Database Backup | `maintenance.run_db_backup` |
| 06:00 | Daily Intelligence Report | `maintenance.generate_daily_report` |

### Weekly Tasks (Automated)

| Schedule | Task | Notes |
|---|---|---|
| Sunday 04:00 UTC | Model Retraining | Requires human approval before promotion |

### Monthly Tasks (Manual)

| Task | Purpose |
|---|---|
| Restore rehearsal | Test that backups are restorable |
| DR runbook review | Verify RTO/RPO targets |
| Data licensing review | Confirm all feeds are still licensed |
| News content policy review | Confirm no unlicensed content is stored |

---

## 4. Infrastructure Health Monitoring

### Health Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /health` | Quick liveness check |
| `GET /api/v1/system/health/deep` | Deep check: PostgreSQL, Redis, MinIO latency |
| `GET /api/v1/system/info` | Environment info and safety gate status |
| `http://localhost:5555` | Flower — Celery worker and task monitor |
| `http://localhost:9090` | Prometheus — raw metrics |
| `http://localhost:3002` | Grafana — operational dashboards |

### Key Prometheus Metrics

| Metric | Description |
|---|---|
| `api_request_count` | API request volume |
| `api_request_latency_seconds` | API latency |
| `api_error_rate` | Error rate |
| `celery_task_success_total` | Successful Celery tasks |
| `celery_task_failure_total` | Failed Celery tasks |
| `queue_backlog` | Celery queue depth |
| `ingestion_duration_seconds` | Time for each ingestion run |
| `indicator_compute_duration_seconds` | Indicator calculation time |
| `pattern_detect_duration_seconds` | Pattern detection time |
| `signal_generate_count` | Signals generated |
| `news_ingest_count` | News items ingested |
| `backup_success_total` | Successful backups |
| `drift_score` | Feature drift (PSI) score |

### Active Alerts

Configure alerts for:

- Data stale or ingestion failed
- Worker down or Redis/PostgreSQL unavailable
- Backup failed
- High queue backlog
- Excessive API errors
- News crawler errors
- Model drift threshold breach
- Disk usage high
- Memory usage high

---

## 5. Data Pipeline Operations

### Data Quality States

| Status | Meaning | Action |
|---|---|---|
| `clean` | Validated OHLCV | Normal |
| `warning` | Minor anomaly detected | Review before signal generation |
| `failed` | Critical validation failure | Block indicators and signals |
| `stale` | No fresh data received | Block signals, alert |
| `incomplete` | Session missing candles | Block pattern detection |
| `adjustment_pending` | Corporate action not applied | Block setup and signal generation |

### Signal Blocking Rules

- Indicators are blocked when data quality is `failed`.
- Pattern detection is blocked when quality is `incomplete`.
- Setup generation is blocked when quality is `adjustment_pending`.
- Signal generation is blocked when quality is `stale` or `failed`.
- Dashboard shows data-quality warning when any block is active.

### Manual Backfill

```bash
docker compose exec api python scripts/backfill_ohlcv.py \
  --symbols IN_EQ_RELIANCE,IN_EQ_TCS \
  --days 90

# Backfill is audit-logged automatically.
# Data quality check runs automatically after backfill.
# Duplicate records are prevented by uniqueness constraints.
```

---

## 6. Corporate Actions

Check the `corporate_actions` table for pending adjustments:

```sql
SELECT symbol, action_type, action_date, applied
FROM corporate_actions
WHERE applied = false
ORDER BY action_date DESC;
```

Apply adjustments via:

```bash
docker compose exec api python scripts/apply_corporate_actions.py --symbol IN_EQ_RELIANCE
```

After applying, data quality status updates and blocked signals are re-evaluated.

---

## 7. Disaster Recovery

### Backup Location

All backups are stored in the `stockai-backups` MinIO bucket as compressed, encrypted `.sql.gz.enc` files.

### Restore Procedure

1. Locate the latest validated backup in MinIO (`stockai-backups` bucket).
2. Decrypt the backup:

   ```bash
   openssl enc -d -aes-256-cbc -in backup.sql.gz.enc -out backup.sql.gz -k $BACKUP_ENCRYPTION_KEY
   ```

3. Restore to PostgreSQL:

   ```bash
   gunzip < backup.sql.gz | docker compose exec -T postgres psql -U stockai stockai
   ```

4. Run post-restore health check:

   ```bash
   curl http://localhost:8000/api/v1/system/health/deep
   ```

5. Run data integrity check:

   ```bash
   docker compose exec api python scripts/post_restore_integrity_check.py
   ```

6. Smoke test the dashboard by loading the Symbol Detail page for at least two symbols.
7. Record the restore event in the audit log.

### DR Targets

| Target | Value |
|---|---|
| RPO (Recovery Point Objective) | 24 hours (daily backup) |
| RTO (Recovery Target Objective) | 4 hours |
| Backup frequency | Daily 03:00 UTC |
| Backup retention | 30 days |
| Monthly restore rehearsal | Required |

---

## 8. Security Protocols

### Authentication

- The API uses token-based authentication with role-based access control.
- Roles: `admin`, `user`, `read_only`.
- Protected endpoints: manual ingestion triggers, setup recomputation, backtest execution, model training, model promotion, report generation.
- All authentication events (login, failure) are audit-logged.

### Network Isolation

- Only the Frontend (3005) and API (8000) are exposed externally.
- PostgreSQL, Redis, MinIO, MLflow, and Flower are on the private Docker network only.
- Flower and MLflow require authentication.
- MinIO has no public buckets.

### SSRF Protection

All news crawlers use:

- Domain allowlist.
- Blocked private IP ranges (RFC 1918, loopback, Docker internal, cloud metadata).
- Redirect limit.
- Response size limit.
- MIME type validation.
- All fetch attempts are logged.

### Audit Logs

All of the following are recorded in the `audit_logs` table:

- Login events and authentication failures.
- Manual ingestion triggers.
- Manual setup recomputation.
- Manual backtest runs.
- Model retraining requests.
- Model promotion and rollback decisions.
- Signal generation.
- Backup and restore events.
- Admin configuration changes.

---

## 9. Model Lifecycle

### Statuses

```
draft → training → candidate → approved → production → retired / rolled_back
```

### Promotion Requirements

A model may only move to `production` when:

- Minimum sample size is satisfied.
- Profit factor is above threshold.
- Expectancy is positive.
- Max drawdown is acceptable.
- Walk-forward test passes.
- Out-of-sample performance is stable.
- Feature drift is within bounds.
- **Human reviewer has approved the promotion.**

### Rolling Back a Model

```bash
curl -X POST http://localhost:8000/api/v1/models/{model_id}/rollback \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

Rollback is audit-logged automatically.

---

## 10. Troubleshooting Guide

| Issue | Potential Cause | Resolution |
|---|---|---|
| No signals generated | Data stale or quality failed | Check `data_quality_checks` table. Trigger manual backfill if needed. |
| Signals blocked with `adjustment_pending` | Corporate action not applied | Run `apply_corporate_actions.py` for the affected symbol. |
| Worker not processing tasks | Redis connection issue | `docker compose restart redis celery-worker` |
| Ingestion failed | Market closed or vendor down | Check market calendar. Check vendor status. Retry after close. |
| Model drift alert | Feature distribution shifted | Review drift scores in MLflow. Trigger retraining if needed. |
| Frontend 403 error | CORS or auth config | Check CORS allowlist in [main.py](file:///d:/Stock%20Market/services/api/main.py). Verify token. |
| Backup failed | MinIO unavailable or disk full | Check MinIO status. Check disk usage. Review `maintenance` task logs. |
| News crawler blocked | SSRF or allowlist issue | Review fetch attempt logs. Verify domain is on allowlist. |
| Pattern not appearing on chart | Pattern in `forming` state | Pattern overlays show `confirmed` patterns only by default. Toggle `forming` in chart settings. |
| Setup rejected | RRR below threshold or checklist score too low | Review setup details. Check indicator and pattern evidence. |

---

## 11. Compliance and Content Policy

- StockAI stores only metadata (headline, URL, timestamp, event type, sentiment) for news unless a full-text license is held.
- Full article text is never stored without a documented content license.
- Users are linked to the original source for all news events.
- Official company pages and exchange filings are the primary trusted sources.
- Social media and unverified commentary are classified Tier 4 and disabled for signal generation by default.
- Real-time exchange data is not displayed without a valid real-time data license.
- All data source licenses are documented in the `data_source_audit` table with `license_type` and `allowed_usage` fields.

---

*StockAI — Internal Market Research Platform. For research use only.*
