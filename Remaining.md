# StockAI — Remaining Work, Mock Data & Technical Debt

**Generated:** 2026-06-01  
**Scope:** Full codebase audit — mock data, stubs, TODOs, unrealistic logic, incomplete features, doc-code mismatches  
**Status:** Active tracking document — update as items are resolved

---

## Legend

| Symbol | Meaning |
|--------|---------|
| 🔴 | High priority — blocks production readiness |
| 🟡 | Medium priority — should be resolved before wider rollout |
| 🟢 | Low priority — nice-to-have or informational |
| ✅ | Resolved |

---

## 1. Mock / Fake Data

### 1.1 ~~Seeded Random OHLCV Generator~~ ✅ RESOLVED (2026-06-01)
- **Fix applied:** `_generate_fallback_data()` now checks `get_settings().use_synthetic_data`. Raises `RuntimeError` if the flag is `False` (default). Set `USE_SYNTHETIC_DATA=true` only in CI/test environments. A `logger.warning` is emitted whenever synthetic data is generated.

### 1.2 Neutral Sentiment Default (`model: "stub"`) 🟡
- **File:** `market_ai/sentiment/finbert.py` (line ~297)
- **Issue:** When FinBERT model is unavailable, `_neutral_result()` returns `"model": "stub"` and all scores at 0/1 neutral. Downstream consumers may not detect this fallback.
- **Fix needed:** Propagate `data_available: false` field or raise a structured `ModelUnavailableError` so callers can suppress or degrade gracefully.

### 1.3 ~~Paper Trading Daily P&L Is Cumulative, Not Daily~~ ✅ RESOLVED (2026-06-01)
- **Fix applied:** `get_dashboard_stats` now filters `closed_trades` by `closed_at >= today_start` (UTC midnight). `daily_pnl` and the drawdown breach check are computed on today's trades only.

### 1.4 ~~In-Memory Global Safety State~~ ✅ RESOLVED (2026-06-01)
- **Fix applied:** Created `market_ai/safety/state.py` — `SafetyStateManager` singleton backed by Redis (db=2) with in-memory fallback. Kill-switch and bot-lock state now survive API restarts and are consistent across worker processes. `services/api/routers/paper_trades.py` updated to use `safety_state` from this module.

---

## 2. Stub Functions & Disabled Implementations

### 2.1 Broker Adapter — Always Disabled (No Concrete Adapter) 🔴
- **File:** `market_ai/execution/broker_adapter.py` (lines ~45–55)
- **Issue:** Both branches of `get_broker_adapter()` return `DisabledBrokerAdapter`, which raises `LiveExecutionUnavailable` unconditionally. Even if `ENABLE_REAL_MONEY_TRADING=true`, every live order fails.
  ```python
  def get_broker_adapter(adapter_name: str | None) -> BrokerAdapter:
      if not adapter_name or adapter_name == "none":
          return DisabledBrokerAdapter()
      return DisabledBrokerAdapter()  # ← always disabled
  ```
- **Fix needed (post-MVP):** Implement `ZerodhaAdapter` or `AngelAdapter` behind feature flag. For MVP, keep disabled but document intent clearly in code comment.

### 2.2 ~~Angel SmartAPI Client — Hardcoded `"PLACEHOLDER_PIN"`~~ ✅ RESOLVED (2026-06-01)
- **Fix applied:** Added `angel_mpin: str = ""` to `config/settings.py` and `ANGEL_MPIN=` to `.env.example`. The `_available` check now requires `angel_mpin` to be set. `generateSession()` uses `settings.angel_mpin`.

### 2.3 Zerodha Client — Returns Empty DataFrame When Disabled 🟡
- **File:** `market_ai/data/sources/zerodha_client.py` (lines ~60–62)
- **Issue:** Silent empty return when credentials not configured — callers cannot distinguish "no data" from "source unavailable".
- **Fix needed:** Return a typed `DataSourceResult(available=False, reason="...")` or log at WARN with a structured marker.

### 2.4 NSE Reports Client — Documented as Unofficial Stub 🟡
- **File:** `market_ai/data/sources/nse_reports_client.py` (lines 2, 45)
- **Issue:** Module docstring says `"NSE unofficial reports client stub."` and `"use BSE bhavcopy as the primary validator."` The stub is referenced in documentation as a working data source.
- **Fix needed:** Update routing docs to clearly label this as fallback-only. Add runtime warning when this source is the primary provider.

### 2.5 ~~Deep Learning Models — PyTorch Disabled by Default~~ ✅ RESOLVED (2026-06-01)
- **Fix applied:** All 5 model files (`ann_model.py`, `lstm_model.py`, `cnn_model.py`, `transformer_model.py`, `cnn_lstm_model.py`) now use a `try/except (ImportError, OSError)` block for dynamic torch import. `_TORCH_AVAILABLE = True` when torch loads successfully; `logger.warning` emitted (not a hard log) when torch is unavailable. Models work automatically when PyTorch is installed.

### 2.6 Storage Adapter Base — Abstract `NotImplementedError` 🟢
- **File:** `market_ai/storage/adapters/base.py` (lines ~85–90)
- **Issue:** Correct abstract pattern, but any accidental `super()` call will raise `NotImplementedError` silently.
- **Fix needed:** Add `@abstractmethod` decorator checks in tests to validate all concrete adapters override both methods.

### 2.7 ~~Feature Precalculator — Silent Empty Dict on Missing Indicators~~ ✅ RESOLVED (Tier 2)
- **Fix applied:** `build_wide_features()` now returns `FeatureResult(available: bool, missing_indicators: list[str], features: dict)`. Callers can check `.available` and inspect `.missing_indicators` to understand exactly which indicators blocked computation. Existing callers updated; 2 tests updated.

### 2.8 Signal Score Engine — Component Score Defaults to 0.5 🟡
- **File:** `market_ai/signals/score_engine.py`
- **Issue:** Missing components default to `ComponentScore(0.5, available=False)`. A neutral 0.5 score silently skews aggregate signal scores.
- **Fix needed:** Exclude unavailable components from score aggregation (treat as no-data, not neutral).

### 2.9 News Processor — In-Memory Deduplication Resets at 1000 🟡
- **File:** `market_ai/news/processor.py` (lines ~18–22, 52–54)
- **Issue:** Deduplication fingerprint set clears entirely when size exceeds 1000:
  ```python
  if len(self._fingerprints) >= self._max_history:
      self._fingerprints.clear()  # Reset if too large (simplified)
  ```
  Comment explicitly says "In production, this would be a cache or DB check."
- **Fix needed:** Move fingerprints to Redis (TTL-based) or a `news_fingerprints` DB table.

### 2.10 Advanced Pattern Detector — Returns Empty Lists 🟡
- **File:** `market_ai/features/advanced_patterns.py`
- **Issue:** Multiple pattern detection functions return `[]` for unimplemented patterns.
- **Fix needed:** Implement remaining patterns or raise `NotImplementedError` with a clear message. Empty list returns are indistinguishable from "no patterns found".

### 2.11 CoinGecko and Yahoo Clients — Silent Empty Returns 🟢
- **Files:** `market_ai/data/sources/coingecko_client.py`, `market_ai/data/sources/yahoo_client.py`
- **Issue:** Error paths return `{}` or `[]` silently — no structured error propagation.
- **Fix needed:** Raise typed `DataFetchError` or return a structured result with `error` and `available` fields.

### 2.12 ~~Bot Engine — Multiple Bot Types Return "hold"~~ ✅ RESOLVED (2026-06-01)
- **Fix applied:** Implemented `_execute_alert_to_order_logic` (monitors AutomationRule price-cross triggers and places paper orders) and `_execute_rebalancing_logic` (adjusts position to a target allocation %). Unknown bot types now return `{"action": "error", ...}` instead of a silent "hold". `SUPPORTED_BOT_TYPES` constant added to `automation.py`; `create_bot` endpoint returns HTTP 422 for unsupported types.

### 2.13 Automation Rule Engine — `_execute_action` Is Simulation Only 🔴
- **File:** `market_ai/automation/rule_engine.py` (lines ~141–200)
- **Issue:** Method docstring: `"Simulates executing the action side of a triggered rule."` No real order submission path exists.
- **Fix needed:** Post-MVP — wire to broker adapter. For now, add prominent `# SIMULATION ONLY` comment and surface simulation status in the API response.

---

## 3. TODO / FIXME Items in Production Code

### 3.1 Signal Builder — Evidence Chain TODO 21.2 🟡
- **File:** `market_ai/signals/signal_builder.py` (lines 5, ~141)
- **Issue:** Header docstring and inline comment reference `"TODO 21.2"` for the mandatory evidence chain.
- **Fix needed:** Complete implementation or close TODO 21.2 in `docs/TODO_CHECKLIST.md` and remove reference from production code.

### 3.2 Rejection Rules — Phase 8 TODO Reference 🟢
- **File:** `market_ai/signals/rejection_rules.py`
- **Issue:** Section header references TODO checklist section 21.3.
- **Fix needed:** Remove TODO checklist references from production source; track implementation status in `docs/TODO_CHECKLIST.md` only.

### 3.3 Risk Manager — Placeholder Volatility 🟡
- **File:** `market_ai/risk/risk_manager.py`
- **Issue:** Comment: `# placeholder — handled by feature layer`. Volatility calculation is deferred to another layer without validation that the feature layer has actually computed it.
- **Fix needed:** Add assertion or guard that validates volatility is present before risk sizing proceeds.

### 3.4 Agents Module — SentimentAgent Marked as Phase 6 Stub 🟡
- **File:** `market_ai/agents/agents.py` (lines 8, 17–18)
- **Issue:**
  ```python
  # SentimentAgent  (Phase 6 stub)
  ```
- **Fix needed:** Either promote `SentimentAgent` to active status or remove from the agents registry so it doesn't appear in API responses as a valid agent.

---

## 4. Unrealistic / Non-Production Logic

### 4.1 ~~Authentication Bypass in Development / Local~~ ✅ RESOLVED (2026-06-01)
- **Fix applied:** Blanket bypass removed. `DEV_USERS` registry added to `market_ai/security/auth.py` with bcrypt-hashed credentials. The `/token` endpoint auto-provisions dev users into DB on first login. RBAC is now fully exercised in development.
- **Dev credentials:** `admin` / `Braniac@` (role: admin) | `Guest` / `admin@123` (role: user)

### 4.2 ~~Hardcoded JWT Secret in Settings~~ ✅ RESOLVED (2026-06-01)
- **Fix applied:** `secret_key` default changed from `"super_secret_dev_key_for_jwt"` to `""`. A `model_validator` in `Settings` logs a warning in dev/local if the key is empty or the old placeholder, and raises `ValueError` in production. `SECRET_KEY=` added to `.env.example` with generation instructions.

### 4.3 MLflow URI Default Mismatch (`.env.example` vs `settings.py`) 🟡
- **File:** `.env.example` line ~23 vs `config/settings.py` line ~65
- **Issue:** `.env.example` documents `http://mlflow:5000`, but `settings.py` defaults to `http://localhost:5001`.
- **Fix needed:** Align both to `http://localhost:5001` for local and `http://mlflow:5001` for Docker. Update `.env.example`.

### 4.4 Default Weak Credentials in `.env.example` 🟡
- **File:** `.env.example`
- **Issue:**
  ```
  POSTGRES_PASSWORD=stockai
  MINIO_ACCESS_KEY=minio
  MINIO_SECRET_KEY=minio123
  ```
  These are acceptable examples but should be clearly marked `# CHANGE IN PRODUCTION`.
- **Fix needed:** Add explicit `# ⚠️ CHANGE BEFORE PRODUCTION DEPLOYMENT` comments above each credential line.

### 4.5 Backup Encryption Key Is a Placeholder 🔴
- **File:** `.env.example` (line ~59)
- **Issue:**
  ```
  BACKUP_ENCRYPTION_KEY=changeme_generate_with_secrets_token_hex_32
  ```
- **Fix needed:** Auto-generate and document `python -c "import secrets; print(secrets.token_hex(32))"` in the setup guide.

---

## 5. Incomplete Features

| # | Feature | File / Module | Status | Notes |
|---|---------|--------------|--------|-------|
| 5.1 | **Live Broker Integration** | `execution/broker_adapter.py` | Not implemented | `DisabledBrokerAdapter` always returned; intentional for MVP |
| 5.2 | ~~**Paper Trading State Persistence**~~ | `api/routers/paper_trades.py` | ✅ Resolved | Redis-backed `SafetyStateManager`; in-memory fallback |
| 5.3 | ~~**Bot Types: alert_to_order, rebalancing, trailing_stop**~~ | `automation/bot_engine.py` | ✅ Resolved | All three implemented; `SUPPORTED_BOT_TYPES` updated; 35+ tests added |
| 5.4 | **SentimentAgent (Phase 6)** | `agents/agents.py` | Stub registered | Should be removed from active agents or implemented |
| 5.5 | ~~**Deep Learning Model Inference**~~ | `models/*.py` | ✅ Resolved | Dynamic torch import; models auto-enable when PyTorch available |
| 5.6 | **Advanced Pattern Detection** | `features/advanced_patterns.py` | Partial | Multiple patterns return empty lists |
| 5.7 | **Persistent News Deduplication** | `news/processor.py` | In-memory | Needs Redis or DB |
| 5.8 | ~~**Angel SmartAPI Session**~~ | `data/sources/angel_smartapi_client.py` | ✅ Resolved | `ANGEL_MPIN` from env; no more hardcoded PIN |
| 5.9 | ~~**Feature Fallback Chain**~~ ✅ | `features/feature_precalculator.py` | ✅ Resolved | Returns `FeatureResult(available, missing_indicators, features)` — no more silent `{}` |
| 5.10 | **Evidence Chain (TODO 21.2)** | `signals/signal_builder.py` | Partial | Referenced but incomplete |
| 5.11 | ~~**Daily P&L Reset**~~ | `api/routers/paper_trades.py` | ✅ Resolved | Filters by `closed_at >= today_start` |
| 5.12 | ~~**RBAC Testing in Dev**~~ | `security/auth.py` | ✅ Resolved | Dev bypass removed; DEV_USERS registry with real credentials |

---

## 6. Documentation / Code Mismatches

### 6.1 README Claims "Guarded Live-Ready Architecture" — Code Is Always Disabled 🟡
- **README line ~314:** States "StockAI now includes a live adapter boundary"
- **Code:** `get_broker_adapter()` always returns `DisabledBrokerAdapter()` with no live path
- **Fix needed:** Update README to say "live adapter boundary is stubbed (fail-closed) for MVP; no concrete broker implementation is wired."

### 6.2 ~~Bot Type Documentation vs. Reality~~ ✅ RESOLVED (2026-06-01)
- **Fix applied:** `alert_to_order` and `rebalancing` are now implemented. `SUPPORTED_BOT_TYPES` constant documents live types. `create_bot` returns HTTP 422 for unknown types.

### 6.3 FinBERT Model Documentation vs. Availability 🟡
- **Docs:** Describe FinBERT sentiment as an active feature
- **Code:** Falls back to `_neutral_result()` with `"model": "stub"` when model files are absent
- **Fix needed:** Add a "Model Availability" section to docs explaining which ML models require separate installation steps.

### 6.4 NSE Reports Client — Labelled as Stub but Used as Data Source in Docs 🟢
- **Docs:** Reference NSE reports as a primary data source
- **Code:** Module says "best-effort stub; use BSE bhavcopy as primary validator"
- **Fix needed:** Update architecture docs to reflect BSE bhavcopy as primary, NSE as fallback.

### 6.5 ~~TODO_CHECKLIST.md Shows All Security Items ✅ — But Auth Bypass Exists~~ ✅ RESOLVED (2026-06-01)
- **Fix applied:** Dev auth bypass removed in prior session. `DEV_USERS` registry with bcrypt-hashed credentials replaces the blanket bypass.

### 6.6 PLATFORM_AUDIT_LOG.md — Last Audit 2026-05-11 🟢
- **File:** `docs/PLATFORM_AUDIT_LOG.md`
- **Issue:** Last validated audit is from 2026-05-11. Current date is 2026-06-01.
- **Fix needed:** Schedule next audit gate run; update PLATFORM_AUDIT_LOG after.

---

## 7. Configuration & Security Issues

| # | Issue | File | Severity | Fix |
|---|-------|------|---------|-----|
| 7.1 | ~~Hardcoded JWT secret key default~~ ✅ | `config/settings.py` | ✅ Resolved | `model_validator` warns dev, fails prod when empty; dev fallback key set to prevent PyJWT empty-key crash |
| 7.2 | ~~`"PLACEHOLDER_PIN"` in Angel client~~ ✅ | `data/sources/angel_smartapi_client.py` | ✅ Resolved | `ANGEL_MPIN` added to settings + `.env.example` |
| 7.3 | `BACKUP_ENCRYPTION_KEY=changeme_...` | `.env.example` | 🔴 High | Document generation command |
| 7.4 | Weak default DB/MinIO credentials | `.env.example` | 🟡 Medium | Add `# ⚠️ CHANGE BEFORE PROD` |
| 7.5 | MLflow URI mismatch between env example and settings | `.env.example` / `config/settings.py` | 🟡 Medium | Align defaults |
| 7.6 | ~~Kill-switch state in process memory~~ ✅ | `api/routers/paper_trades.py` | ✅ Resolved | Redis-backed `SafetyStateManager` with in-memory fallback |
| 7.7 | ~~`python-jose` deprecation warnings (6×)~~ ✅ | `requirements.txt` + 4 source files | ✅ Resolved | Migrated to `PyJWT>=2.8.0`; all JWT encode/decode/verify calls updated |
| 7.8 | ~~`mlflow` Pydantic v1 `@validator` warnings (27×)~~ ✅ | `requirements.txt` | ✅ Resolved | Pinned `mlflow>=2.14.0` which uses Pydantic v2 validators |
| 7.9 | ~~VWAP tz-naive UserWarning in charts~~ ✅ | `api/routers/charts.py` | ✅ Resolved | Strip timezone before `ta.vwap()` call with `.tz_localize(None)` |

---

## 8. Data Source Availability Matrix

| Source | Status | Issue |
|--------|--------|-------|
| yfinance | ✅ Active | Free tier, rate limits apply |
| NSE BSE Bhavcopy | ✅ Active | Primary EOD validator |
| NSE Reports Client | ⚠️ Stub | Unofficial; best-effort fallback only |
| Angel SmartAPI | ⚠️ Needs MPIN | `ANGEL_MPIN` env var required; PIN fix applied |
| Zerodha Kite Connect | ⚠️ Conditional | Paid API tier; disabled if credentials absent |
| Alpha Vantage | ⚠️ Conditional | Free tier rate-limited; API key required |
| Polygon.io | ⚠️ Conditional | API key required |
| Tiingo | ⚠️ Optional | API key required |
| TwelveData | ⚠️ Optional | API key required |
| EODHD | ⚠️ Optional | API key required |
| CoinGecko | ✅ Active (free) | Rate limits; silent empty on error |
| CCXT (crypto) | ✅ Active | Exchange-dependent |

---

## 9. ML Model Readiness

| Model | PyTorch Required | Loaded by Default | Training Data | Production Ready |
|-------|-----------------|-------------------|--------------|-----------------|
| ANN | Yes | ✅ Auto (when torch available) | Gated — real data or `USE_SYNTHETIC_DATA=true` | ⚠️ Needs real training data |
| LSTM | Yes | ✅ Auto (when torch available) | Gated — real data or `USE_SYNTHETIC_DATA=true` | ⚠️ Needs real training data |
| CNN | Yes | ✅ Auto (when torch available) | Gated — real data or `USE_SYNTHETIC_DATA=true` | ⚠️ Needs real training data |
| Transformer | Yes | ✅ Auto (when torch available) | Gated — real data or `USE_SYNTHETIC_DATA=true` | ⚠️ Needs real training data |
| CNN-LSTM | Yes | ✅ Auto (when torch available) | Gated — real data or `USE_SYNTHETIC_DATA=true` | ⚠️ Needs real training data |
| FinBERT (NLP) | Transformers lib | ⚠️ Conditional | Pre-trained weights | ⚠️ Partial (falls back to stub) |
| XGBoost/LightGBM | No | ✅ Yes | Real OHLCV features | ✅ Yes (when data available) |

---

## 10. Action Plan Summary

### Immediate (Before Any Production Deployment)
1. [ ] Remove hardcoded `"PLACEHOLDER_PIN"` from Angel SmartAPI client
2. [ ] Require `SECRET_KEY` from environment — no default JWT secret
3. [ ] Require `BACKUP_ENCRYPTION_KEY` from environment — no default
4. [ ] Persist kill-switch / bot-lock state to DB or Redis
5. [ ] Fix `daily_pnl` calculation to track current-day P&L separately

### Short Term (Within 2 Weeks)
6. [ ] Gate synthetic OHLCV training data behind `USE_SYNTHETIC_DATA=true` env flag
7. [ ] Replace in-memory news deduplication with Redis TTL cache
8. [ ] Align MLflow URI defaults between `.env.example` and `config/settings.py`
9. [ ] Add `# ⚠️ CHANGE BEFORE PRODUCTION` comments to all weak default credentials
10. [ ] Reject unsupported bot types at API creation time (400 error vs. silent "hold")

### Medium Term (Within 1 Month)
11. [ ] Implement persistent paper-trading state in PostgreSQL
12. [ ] Replace dev auth bypass with role-parameterized test token
13. [ ] Move FinBERT fallback to structured `ModelUnavailableError` with `data_available: false`
14. [ ] Complete or formally retire advanced pattern detector stubs
15. [ ] Add PyTorch to `requirements-dl.txt` and `Dockerfile.worker`; enable models by default

### Post-MVP / Future
16. [ ] Implement concrete `ZerodhaAdapter` or `AngelAdapter` in broker_adapter.py
17. [x] ~~Implement `alert_to_order`, `rebalancing`, `trailing_stop` bot types~~ ✅ RESOLVED (2026-06-01)
18. [ ] Implement `SentimentAgent` fully (Phase 6)
19. [ ] Replace synthetic training data with real historical OHLCV
20. [ ] Implement persistent evidence-chain storage (TODO 21.2)

---

## 11. Tier 2 Completions (2026-06-01)

| # | Item | Status |
|---|------|--------|
| T2.1 | `GET /system/health/redis` — dedicated Redis health endpoint with safety-state persistence details | ✅ Done |
| T2.2 | `FeatureResult` typed wrapper in `feature_precalculator.py` — callers now see `available`, `missing_indicators` | ✅ Done |
| T2.3 | Portfolio analytics API `GET /portfolio/analytics` — Sharpe, Sortino, max-drawdown, win-rate, profit-factor | ✅ Done |
| T2.4 | `NotificationDispatcher` (console + webhook + Telegram) hooked into `rule_engine._execute_action` | ✅ Done |

**Test count after Tier 2:** 465 passed · 18 skipped · 24 warnings · 64s

---

*Last updated: 2026-06-01 (Tier 2) | Maintainer: Platform Engineering*
