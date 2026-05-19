# Phase 01 Checklist - Core Foundation

Status: done

## Acceptance Map

- [x] Auth hardening
- [x] User profile and preferences persistence
- [x] Session controls (revoke single, logout current, revoke others, retention cap)
- [x] Deterministic RBAC checks for admin-only endpoints
- [x] Auth/session unit + integration regression coverage
- [x] Quick quality gate green after each increment
- [x] App shell requirements complete against specification
- [x] Phase 01 release notes captured
- [x] Phase 01 full gate passed
- [x] Phase 01 sign-off notes captured

## Verification Evidence

- Quick gate command: python scripts/project_health.py --scope quick
- Latest quick gate: PASSED
- Key auth tests:
  - tests/unit/test_auth.py
  - tests/unit/test_auth_current_user.py
  - tests/unit/test_auth_sessions.py
  - tests/integration/test_auth_api.py
  - tests/integration/test_rbac_admin_routes.py
- Key app shell files:
  - services/frontend/index.html
  - services/frontend/style.css
  - services/frontend/app.js
- Release notes:
  - docs/phases/phase_01_release_notes.md
- Full gate runbook:
  - docs/phases/phase_01_full_gate_runbook.md

## Open Items

- [x] Capture phase sign-off notes in docs/phases
- [x] Re-run full gate with Docker + reachable postgres and attach evidence
- [x] Mark Phase 1 complete and transition to Phase 2 baseline
