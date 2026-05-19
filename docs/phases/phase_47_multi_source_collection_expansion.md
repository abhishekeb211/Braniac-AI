# Phase 47: Multi-Source Collection Expansion

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


Phase 47 operationalizes the consolidated provider list into a machine-readable, phase-aware ingestion catalog.

## Goals

- Introduce a canonical provider catalog for US, India, and crypto toolchains.
- Keep existing source routing stable while enabling optional providers behind flags/credentials.
- Establish tests that protect catalog completeness and phase mapping continuity.

## Components

### Provider Catalog

- File: `market_ai/data/sources/provider_catalog.py`
- Provides:
  - `tool_catalog()`
  - `tools_by_phase(phase)`
  - `tools_by_category(category)`
  - `quick_install_profiles()`
  - `architecture_recommendations()`

### Source Namespace Export

- File: `market_ai/data/sources/__init__.py`
- Re-exports catalog helpers for API/service consumers.

### DataSource Type Expansion

- File: `config/settings.py`
- Extends `DataSource` literals for optional providers.

## Verification

- Test file: `tests/unit/test_phase_47_provider_catalog.py`
- Coverage:
  - Catalog includes 40+ tools.
  - Phase mapping exists for phases 47, 48, 49, and 50.
  - Quick install and architecture profile dictionaries are available.

## Exit Criteria

- Catalog and tests merged.
- Legacy fetch routes unaffected.
- Optional dependency profile available for staged installation.
