# Phase 01 Release Notes - Core Foundation

Date: 2026-05-17
Status: done

## Scope Delivered

- Authentication hardening and JWT session linkage with server-side session validation.
- Session management endpoints:
  - list sessions
  - revoke specific session
  - logout current session
  - revoke all other sessions
  - active-session retention cap enforcement during login
- User profile and preference persistence with stricter validation contracts.
- Deterministic admin RBAC enforcement on sensitive endpoints.
- Frontend application shell parity updates:
  - top navigation/header action controls
  - sidebar and workspace shell consistency
  - market status bar
  - notification center drawer
  - user settings drawer
  - global search with command palette behavior
  - keyboard shortcut manager modal
- Phase tracking artifacts and checklist updates.

## Verification Summary

- Targeted auth/session/RBAC tests: passing.
- App-shell changes introduced no backend regressions.
- Latest quick health gate: PASSED.
- Latest command: python scripts/project_health.py --scope quick
- Latest full gate: PASSED.
- Latest command: python scripts/phase_01_full_gate.py .

## Known Non-Blocking Warnings

- Requests dependency warning from urllib3/chardet compatibility in local environment.
- Deprecation warnings in third-party dependencies and legacy query regex usage.

## Remaining for Formal Phase Sign-Off

- None. Phase 1 sign-off is complete.
