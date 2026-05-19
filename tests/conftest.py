"""
Root test conftest.

Collection guard
────────────────
Integration tests require asyncpg (transitively imported by
``market_ai.db.session`` via SQLAlchemy's asyncpg dialect).
If asyncpg is not installed, we exclude the entire ``integration/``
directory *before* pytest tries to import any conftest or test module
inside it — avoiding the ModuleNotFoundError that would otherwise
crash collection.

This guard must live here (in the root test conftest) rather than in
``tests/integration/conftest.py``, because conftest files in
sub-directories are loaded during the same initial startup phase and
module-level ``pytest.skip()`` in a conftest aborts the whole session.
"""

from __future__ import annotations

import importlib.util

# ── Integration skip guard ────────────────────────────────────────────────────
# collect_ignore_glob is a standard pytest hook variable: any path matching
# a glob in this list is silently excluded from collection.
collect_ignore_glob: list[str] = []

if importlib.util.find_spec("asyncpg") is None:
    collect_ignore_glob = ["integration/*"]


import pytest
import gc

@pytest.fixture(autouse=True)
def force_garbage_collection():
    yield
    gc.collect()
