# StockAI Enterprise Documentation Baseline

Status: active
Version: 2026.05.19-w1
Owner: platform engineering
Scope: all documentation under `docs/` and root governance docs

## Purpose

Define a single enterprise baseline for documentation quality, consistency, and evidence discipline. This baseline is used to normalize existing docs and govern future updates.

## Documentation Contract

Each primary document should include the following metadata fields near the top:

- Status (active, reference, historical)
- Last reviewed date
- Owner
- Source of truth scope
- Audience

Each document should also follow these content requirements:

1. State current scope and boundaries clearly.
2. Separate implemented behavior from planned/future behavior.
3. Link claims to evidence sources (code, scripts, audit logs, or test artifacts).
4. Avoid unverifiable language (guaranteed outcomes, unsupported performance promises).
5. Include change impact notes for operations, security, and recovery where relevant.

## Canonical Source Map

- Architecture canonical doc: `docs/ARCHITECTURE_SYSTEM_DESIGN.md`
- Process and release governance: `docs/PROJECT_PROCESS.md`
- Operational health evidence: `docs/PLATFORM_AUDIT_LOG.md`
- Code-level gate truth: `scripts/project_health.py`
- Safety gate truth: `config/settings.py`
- Feature reference inventory: `docs/features/FEATURE_INDEX.md`

## Document Classifications

Use these classifications to reduce ambiguity:

- Active: current operational source intended for regular use
- Reference: deep technical detail that supports active docs
- Historical: phase and artifact records retained for traceability

Recommended mapping:

- `docs/phases/*.md` and `docs/phases/artifacts/*.md`: historical
- `docs/features/*.md`: reference
- architecture/process/maintenance/audit docs: active

## Wave 1 Completed Work

1. Added hybrid enterprise report in root: `project_report.md`
2. Added mirrored report in docs: `docs/project_report.md`
3. Added this baseline contract file
4. Added governance links in `README.md`
5. Added documentation lifecycle policy in `docs/PROJECT_PROCESS.md`

## Wave 2 Completion Summary

1. Metadata headers normalized across all markdown files in `docs/`.
2. Historical labels applied to phase and artifact documentation.
3. Compliance scan completed with full coverage.
4. Remaining next step: refresh runtime audit metrics with a new full gate run.
5. Remaining next step: add docs consistency automation (staleness + required metadata checks).

## Review Cadence

- Weekly: update audit and project report freshness
- Monthly: full docs consistency review
- Release events: mandatory update of affected active docs
