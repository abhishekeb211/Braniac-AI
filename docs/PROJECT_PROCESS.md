# StockAI Project Process

Status: active
Owner: platform engineering
Audience: engineering and release stakeholders
Last reviewed: 2026-05-19
Document class: active

StockAI uses a local-first quality gate. The default workflow is:

```bash
python scripts/project_health.py --scope quick
```

Use `quick` before committing or handing off work. Use `full` before release, production deploy, or changes that affect Docker services, migrations, worker tasks, or integration APIs.

## Definition of Done

A change is done only when:

- `python scripts/project_health.py --scope quick` passes.
- Relevant unit tests were added or updated for the changed behavior.
- Safety gates remain intact: real-money trading and auto-order placement stay disabled.
- Training-cache audit passes after safe local duplicate-bucket repair.
- README or docs are updated when commands, workflows, APIs, or operating procedures change.

## Gate Scopes

| Scope | Command | Purpose |
|---|---|---|
| Quick | `python scripts/project_health.py --scope quick` | Local development gate: Ruff, unit tests, config safety, training-cache repair, training-cache audit. |
| Full | `python scripts/project_health.py --scope full` | Release gate: all quick checks plus Docker integration tests through `docker-compose.integration.yml`. |
| Report only | `python scripts/project_health.py --scope quick --no-fix` | Shows repairable cache issues without mutating the local training cache. |
| Automation | `python scripts/project_health.py --scope quick --json` | Emits machine-readable results for scripts or dashboards. |

## Change Tiers

| Tier | Examples | Required Gate |
|---|---|---|
| Tier 1 | Docs, narrow unit-tested logic, CLI display changes | Quick |
| Tier 2 | API router behavior, model training flow, cache/data quality behavior, worker tasks | Quick plus targeted integration or smoke checks |
| Tier 3 | Docker, database migrations, auth/RBAC, deployment, backup/restore, cross-service contracts | Full |

## Release Checklist

Before release:

- Run `python scripts/project_health.py --scope full`.
- Confirm `.env.example` documents any new required settings.
- Confirm Alembic migrations are present for schema changes.
- Confirm operational docs mention any new task, schedule, endpoint, or recovery step.
- Confirm model or signal behavior changes still require human review where applicable.
- Record known warnings and residual risks in release notes.

## Rollback Expectations

- Code-only changes: revert the changed files and rerun the quick gate.
- Database changes: use Alembic downgrade only if the migration explicitly supports it; otherwise restore from backup according to the maintenance manual.
- Training-cache issues: run `python scripts/repair_training_cache.py --symbols "<symbols>" --timeframes "<frames>" --apply`, then rerun the quick gate.
- Model promotion issues: use the existing model governance rollback path and audit the decision.

## Tooling Policy

- Ruff is the first static gate and intentionally starts conservative.
- Type checking is deferred until the codebase has a dedicated typing cleanup pass.
- The project health command is local/Docker-only; no remote CI provider is assumed.
- Auto-repair is limited to offline training-cache bucket compaction. Production database state, migrations, and market data records are never repaired by the project health gate.

## Documentation Lifecycle Policy

Documentation changes are governed as first-class release artifacts.

1. Active documentation sources must be updated in the same change set as behavior changes.
2. Claims in active docs must map to code, scripts, tests, or audit artifacts.
3. Historical phase docs remain traceability records and should not override active canonical docs.
4. Enterprise baseline requirements are defined in `docs/ENTERPRISE_DOCUMENTATION_BASELINE.md`.
5. Project status should be refreshed through `project_report.md` and `docs/project_report.md` on a regular cadence.
