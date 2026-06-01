# StockAI Platform — Project Directory and File Index

Status: reference
Owner: platform engineering
Audience: engineering and operations stakeholders
Last reviewed: 2026-05-20
Document class: reference

This document contains a complete, granular, and fully-mapped index of all files in the **StockAI** repository. Every file listed here is hyperlinked with direct links to the physical workspace for seamless navigation and maintenance.

## Table of Contents
- [Root Directory](#root-directory)
- [config](#config)
- [docs](#docs)
- [market_ai](#market_ai)
- [market_ai/agents](#market_aiagents)
- [market_ai/automation](#market_aiautomation)
- [market_ai/backtesting](#market_aibacktesting)
- [market_ai/data](#market_aidata)
- [market_ai/db](#market_aidb)
- [market_ai/features](#market_aifeatures)
- [market_ai/forecasting](#market_aiforecasting)
- [market_ai/forecasting/adapters](#market_aiforecastingadapters)
- [market_ai/models](#market_aimodels)
- [market_ai/monitoring](#market_aimonitoring)
- [market_ai/news](#market_ainews)
- [market_ai/notifications](#market_ainotifications)
- [market_ai/playbooks](#market_aiplaybooks)
- [market_ai/research](#market_airesearch)
- [market_ai/research/adapters](#market_airesearchadapters)
- [market_ai/reporting](#market_aireporting)
- [market_ai/reports](#market_aireports)
- [market_ai/risk](#market_airisk)
- [market_ai/security](#market_aisecurity)
- [market_ai/sentiment](#market_aisentiment)
- [market_ai/signals](#market_aisignals)
- [market_ai/storage](#market_aistorage)
- [market_ai/storage/adapters](#market_aistorageadapters)
- [market_ai/strategies](#market_aistrategies)
- [market_ai/ta](#market_aita)
- [market_ai/ta/adapters](#market_aitaadapters)
- [market_ai/visualization](#market_aivisualization)
- [market_ai/visualization/adapters](#market_aivisualizationadapters)
- [monitoring](#monitoring)
- [scratch](#scratch)
- [scripts](#scripts)
- [services](#services)
- [services/api](#servicesapi)
- [services/nginx](#servicesnginx)
- [services/worker](#servicesworker)
- [tests](#tests)
- [tests/integration](#testsintegration)
- [tests/integration_live](#testsintegration_live)
- [tests/unit](#testsunit)

---

## Root Directory

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [README.md](file:///d:/Stock%20Market/README.md)<br>`README.md` | 18934 | StockAI — Internal Market Research Platform |
| [alembic.ini](file:///d:/Stock%20Market/alembic.ini)<br>`alembic.ini` | 671 | No specific description available. |
| [deploy.ps1](file:///d:/Stock%20Market/deploy.ps1)<br>`deploy.ps1` | 4002 | No specific description available. |
| [docker-compose.integration.yml](file:///d:/Stock%20Market/docker-compose.integration.yml)<br>`docker-compose.integration.yml` | 2451 | No specific description available. |
| [docker-compose.yml](file:///d:/Stock%20Market/docker-compose.yml)<br>`docker-compose.yml` | 9148 | No specific description available. |
| [pytest.ini](file:///d:/Stock%20Market/pytest.ini)<br>`pytest.ini` | 265 | No specific description available. |

## config

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/config/__init__.py)<br>`config/__init__.py` | 0 | No docstring or main definition found. |
| [settings.py](file:///d:/Stock%20Market/config/settings.py)<br>`config/settings.py` | 5418 | Contains definition: class Settings(BaseSettings): |

## docs

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [FRONTEND_E2E_TEST_LOG.md](file:///d:/Stock%20Market/docs/FRONTEND_E2E_TEST_LOG.md)<br>`docs/FRONTEND_E2E_TEST_LOG.md` | 3583 | StockAI: Frontend E2E Test Log & UX Analysis |
| [FULL_TRADING_PLATFORM_SPECIFICATION.md](file:///d:/Stock%20Market/docs/FULL_TRADING_PLATFORM_SPECIFICATION.md)<br>`docs/FULL_TRADING_PLATFORM_SPECIFICATION.md` | 36846 | Implementation Plan for Full Trading Platform Feature Set |
| [MAINTENANCE_MANUAL.md](file:///d:/Stock%20Market/docs/MAINTENANCE_MANUAL.md)<br>`docs/MAINTENANCE_MANUAL.md` | 11412 | StockAI Maintenance & Operations Manual |
| [PLATFORM_AUDIT_LOG.md](file:///d:/Stock%20Market/docs/PLATFORM_AUDIT_LOG.md)<br>`docs/PLATFORM_AUDIT_LOG.md` | 4962 | StockAI Platform Health & Audit Log |
| [PROJECT_DIRECTORY_MAP.md](file:///d:/Stock%20Market/docs/PROJECT_DIRECTORY_MAP.md)<br>`docs/PROJECT_DIRECTORY_MAP.md` | 65889 | StockAI Platform — Project Directory and File Index |
| [PROJECT_PROCESS.md](file:///d:/Stock%20Market/docs/PROJECT_PROCESS.md)<br>`docs/PROJECT_PROCESS.md` | 3247 | StockAI Project Process |
| [TODO_CHECKLIST.md](file:///d:/Stock%20Market/docs/TODO_CHECKLIST.md)<br>`docs/TODO_CHECKLIST.md` | 30765 | StockAI Implementation TODO Checklist |
| [VIDEO_RECORDING_SCRIPT.md](file:///d:/Stock%20Market/docs/VIDEO_RECORDING_SCRIPT.md)<br>`docs/VIDEO_RECORDING_SCRIPT.md` | 15263 | StockAI Platform: Video Demo Recording Guide & Script |
| [ml_model_verification_plan.md](file:///d:/Stock%20Market/docs/ml_model_verification_plan.md)<br>`docs/ml_model_verification_plan.md` | 17521 | StockAI Machine Learning Model End-to-End (E2E) Verification Plan |
| [pattern_recognition_verification_plan.md](file:///d:/Stock%20Market/docs/pattern_recognition_verification_plan.md)<br>`docs/pattern_recognition_verification_plan.md` | 22044 | StockAI Automated Pattern Recognition End-to-End (E2E) Verification Plan |
| [phase_01_docker_compose_stack_orchestration_and_private_network_segregation.md](file:///d:/Stock%20Market/docs/phases/phase_01_docker_compose_stack_orchestration_and_private_network_segregation.md)<br>`docs/phases/phase_01_docker_compose_stack_orchestration_and_private_network_segregation.md` | 3892 | Phase 01: Docker-Compose Stack Orchestration & Private Network Segregation |
| [phase_02_environment_configuration_schemas_and_hardened_safety_gate_validation.md](file:///d:/Stock%20Market/docs/phases/phase_02_environment_configuration_schemas_and_hardened_safety_gate_validation.md)<br>`docs/phases/phase_02_environment_configuration_schemas_and_hardened_safety_gate_validation.md` | 3605 | Phase 02: Environment Configuration Schemas & Hardened Safety Gate Validation |
| [phase_03_high_security_user_authentication_and_rbac_role_based_access_control.md](file:///d:/Stock%20Market/docs/phases/phase_03_high_security_user_authentication_and_rbac_role_based_access_control.md)<br>`docs/phases/phase_03_high_security_user_authentication_and_rbac_role_based_access_control.md` | 3908 | Phase 03: High-Security User Authentication & RBAC (Role-Based Access Control) |
| [phase_04_private_container_hardening_and_reverse_proxy_setup.md](file:///d:/Stock%20Market/docs/phases/phase_04_private_container_hardening_and_reverse_proxy_setup.md)<br>`docs/phases/phase_04_private_container_hardening_and_reverse_proxy_setup.md` | 3525 | Phase 04: Private Container Hardening & Reverse Proxy Setup |
| [phase_05_centralized_production_grade_audit_logger.md](file:///d:/Stock%20Market/docs/phases/phase_05_centralized_production_grade_audit_logger.md)<br>`docs/phases/phase_05_centralized_production_grade_audit_logger.md` | 3635 | Phase 05: Centralized Production-Grade Audit Logger |
| [phase_06_market_calendar_engine_and_holiday_calendars_nse_bse_nyse_nasdaq.md](file:///d:/Stock%20Market/docs/phases/phase_06_market_calendar_engine_and_holiday_calendars_nse_bse_nyse_nasdaq.md)<br>`docs/phases/phase_06_market_calendar_engine_and_holiday_calendars_nse_bse_nyse_nasdaq.md` | 3583 | Phase 06: Market Calendar Engine & Holiday Calendars (NSE, BSE, NYSE, NASDAQ) |
| [phase_07_utc_timestamp_normalization_and_double_timestamp_model.md](file:///d:/Stock%20Market/docs/phases/phase_07_utc_timestamp_normalization_and_double_timestamp_model.md)<br>`docs/phases/phase_07_utc_timestamp_normalization_and_double_timestamp_model.md` | 3482 | Phase 07: UTC Timestamp Normalization & Double-Timestamp Model |
| [phase_08_core_relational_and_time_series_schemas_postgres_timescaledb.md](file:///d:/Stock%20Market/docs/phases/phase_08_core_relational_and_time_series_schemas_postgres_timescaledb.md)<br>`docs/phases/phase_08_core_relational_and_time_series_schemas_postgres_timescaledb.md` | 3551 | Phase 08: Core Relational and Time-Series Schemas (Postgres/TimescaleDB) |
| [phase_09_eod_market_ingestion_workers_celery_and_yfinance_apis.md](file:///d:/Stock%20Market/docs/phases/phase_09_eod_market_ingestion_workers_celery_and_yfinance_apis.md)<br>`docs/phases/phase_09_eod_market_ingestion_workers_celery_and_yfinance_apis.md` | 3405 | Phase 09: EOD Market Ingestion Workers (Celery & yfinance/APIs) |
| [phase_10_manual_range_based_backfill_cli_and_protected_api_ingestor.md](file:///d:/Stock%20Market/docs/phases/phase_10_manual_range_based_backfill_cli_and_protected_api_ingestor.md)<br>`docs/phases/phase_10_manual_range_based_backfill_cli_and_protected_api_ingestor.md` | 3571 | Phase 10: Manual Range-Based Backfill CLI & Protected API Ingestor |
| [phase_11_corporate_action_database_tracker.md](file:///d:/Stock%20Market/docs/phases/phase_11_corporate_action_database_tracker.md)<br>`docs/phases/phase_11_corporate_action_database_tracker.md` | 3454 | Phase 11: Corporate Action Database Tracker |
| [phase_12_historical_price_backward_adjustment_engine.md](file:///d:/Stock%20Market/docs/phases/phase_12_historical_price_backward_adjustment_engine.md)<br>`docs/phases/phase_12_historical_price_backward_adjustment_engine.md` | 3556 | Phase 12: Historical Price backward-Adjustment Engine |
| [phase_13_technical_indicator_engine___simple_and_exponential_moving_averages_sma_ema.md](file:///d:/Stock%20Market/docs/phases/phase_13_technical_indicator_engine___simple_and_exponential_moving_averages_sma_ema.md)<br>`docs/phases/phase_13_technical_indicator_engine___simple_and_exponential_moving_averages_sma_ema.md` | 3602 | Phase 13: Technical Indicator Engine - Simple and Exponential Moving Averages (SMA/EMA) |
| [phase_14_technical_indicator_engine___volatility_and_oscillators_rsi_macd_bollinger_bands.md](file:///d:/Stock%20Market/docs/phases/phase_14_technical_indicator_engine___volatility_and_oscillators_rsi_macd_bollinger_bands.md)<br>`docs/phases/phase_14_technical_indicator_engine___volatility_and_oscillators_rsi_macd_bollinger_bands.md` | 3821 | Phase 14: Technical Indicator Engine - Volatility and Oscillators (RSI, MACD, Bollinger Bands) |
| [phase_15_technical_indicator_engine___trend_and_volume_indicators_aroon_stochastic_adx_obv_cci_zigzag.md](file:///d:/Stock%20Market/docs/phases/phase_15_technical_indicator_engine___trend_and_volume_indicators_aroon_stochastic_adx_obv_cci_zigzag.md)<br>`docs/phases/phase_15_technical_indicator_engine___trend_and_volume_indicators_aroon_stochastic_adx_obv_cci_zigzag.md` | 3534 | Phase 15: Technical Indicator Engine - Trend and Volume Indicators (Aroon, Stochastic, ADX, OBV, CCI, ZigZag) |
| [phase_16_derived_features_pre_calculator_engine.md](file:///d:/Stock%20Market/docs/phases/phase_16_derived_features_pre_calculator_engine.md)<br>`docs/phases/phase_16_derived_features_pre_calculator_engine.md` | 3443 | Phase 16: Derived Features Pre-calculator Engine |
| [phase_17_multi_level_data_quality_check_engine_ohlcv_validation.md](file:///d:/Stock%20Market/docs/phases/phase_17_multi_level_data_quality_check_engine_ohlcv_validation.md)<br>`docs/phases/phase_17_multi_level_data_quality_check_engine_ohlcv_validation.md` | 3492 | Phase 17: Multi-Level Data Quality Check Engine (OHLCV Validation) |
| [phase_18_quality_status_blocking_rule_guard.md](file:///d:/Stock%20Market/docs/phases/phase_18_quality_status_blocking_rule_guard.md)<br>`docs/phases/phase_18_quality_status_blocking_rule_guard.md` | 3503 | Phase 18: Quality-Status Blocking Rule Guard |
| [phase_19_single_candlestick_pattern_recognition_engine.md](file:///d:/Stock%20Market/docs/phases/phase_19_single_candlestick_pattern_recognition_engine.md)<br>`docs/phases/phase_19_single_candlestick_pattern_recognition_engine.md` | 3569 | Phase 19: Single-Candlestick Pattern Recognition Engine |
| [phase_20_multi_candlestick_pattern_recognition_engine.md](file:///d:/Stock%20Market/docs/phases/phase_20_multi_candlestick_pattern_recognition_engine.md)<br>`docs/phases/phase_20_multi_candlestick_pattern_recognition_engine.md` | 3502 | Phase 20: Multi-Candlestick Pattern Recognition Engine |
| [phase_21_geometric_swing_point_and_pivot_detection.md](file:///d:/Stock%20Market/docs/phases/phase_21_geometric_swing_point_and_pivot_detection.md)<br>`docs/phases/phase_21_geometric_swing_point_and_pivot_detection.md` | 3463 | Phase 21: Geometric Swing-Point & Pivot Detection |
| [phase_22_double_top_and_double_bottom_pattern_tracker.md](file:///d:/Stock%20Market/docs/phases/phase_22_double_top_and_double_bottom_pattern_tracker.md)<br>`docs/phases/phase_22_double_top_and_double_bottom_pattern_tracker.md` | 3527 | Phase 22: Double Top and Double Bottom Pattern Tracker |
| [phase_23_continuations_chart_patterns_engine_flags_and_triangles.md](file:///d:/Stock%20Market/docs/phases/phase_23_continuations_chart_patterns_engine_flags_and_triangles.md)<br>`docs/phases/phase_23_continuations_chart_patterns_engine_flags_and_triangles.md` | 3486 | Phase 23: Continuations Chart Patterns Engine (Flags & Triangles) |
| [phase_24_advanced_geometric_patterns_engine_head_and_shoulders_wedges_pennants.md](file:///d:/Stock%20Market/docs/phases/phase_24_advanced_geometric_patterns_engine_head_and_shoulders_wedges_pennants.md)<br>`docs/phases/phase_24_advanced_geometric_patterns_engine_head_and_shoulders_wedges_pennants.md` | 3514 | Phase 24: Advanced Geometric Patterns Engine (Head & Shoulders, Wedges, Pennants) |
| [phase_25_anish_singh_thakur_style_8_point_checklist_evaluator.md](file:///d:/Stock%20Market/docs/phases/phase_25_anish_singh_thakur_style_8_point_checklist_evaluator.md)<br>`docs/phases/phase_25_anish_singh_thakur_style_8_point_checklist_evaluator.md` | 3522 | Phase 25: Anish Singh Thakur-Style 8-Point Checklist Evaluator |
| [phase_28_setup_validation_schemas_and_hard_rejection_rules.md](file:///d:/Stock%20Market/docs/phases/phase_28_setup_validation_schemas_and_hard_rejection_rules.md)<br>`docs/phases/phase_28_setup_validation_schemas_and_hard_rejection_rules.md` | 3473 | Phase 28: Setup Validation Schemas & Hard Rejection Rules |
| [phase_29_risk_reward_calculation_and_capital_sizing_engine.md](file:///d:/Stock%20Market/docs/phases/phase_29_risk_reward_calculation_and_capital_sizing_engine.md)<br>`docs/phases/phase_29_risk_reward_calculation_and_capital_sizing_engine.md` | 3556 | Phase 29: Risk-Reward Calculation & Capital Sizing Engine |
| [phase_30_point_in_time_backtesting_simulator.md](file:///d:/Stock%20Market/docs/phases/phase_30_point_in_time_backtesting_simulator.md)<br>`docs/phases/phase_30_point_in_time_backtesting_simulator.md` | 3500 | Phase 30: Point-in-Time Backtesting Simulator |
| [phase_31_realistic_cost_models_and_performance_metrics_aggregator.md](file:///d:/Stock%20Market/docs/phases/phase_31_realistic_cost_models_and_performance_metrics_aggregator.md)<br>`docs/phases/phase_31_realistic_cost_models_and_performance_metrics_aggregator.md` | 3485 | Phase 31: Realistic Cost Models & Performance Metrics Aggregator |
| [phase_32_walk_forward_validation_engine.md](file:///d:/Stock%20Market/docs/phases/phase_32_walk_forward_validation_engine.md)<br>`docs/phases/phase_32_walk_forward_validation_engine.md` | 3493 | Phase 32: Walk-Forward Validation Engine |
| [phase_33_human_review_and_setup_promotion_workflow_registry.md](file:///d:/Stock%20Market/docs/phases/phase_33_human_review_and_setup_promotion_workflow_registry.md)<br>`docs/phases/phase_33_human_review_and_setup_promotion_workflow_registry.md` | 3626 | Phase 33: Human Review & Setup Promotion Workflow Registry |
| [phase_34_ssrf_protected_news_and_announcements_crawler.md](file:///d:/Stock%20Market/docs/phases/phase_34_ssrf_protected_news_and_announcements_crawler.md)<br>`docs/phases/phase_34_ssrf_protected_news_and_announcements_crawler.md` | 3452 | Phase 34: SSRF-Protected News & Announcements Crawler |
| [phase_35_fair_use_news_processor_and_deduplicator.md](file:///d:/Stock%20Market/docs/phases/phase_35_fair_use_news_processor_and_deduplicator.md)<br>`docs/phases/phase_35_fair_use_news_processor_and_deduplicator.md` | 3478 | Phase 35: Fair-Use News Processor and Deduplicator |
| [phase_36_llm_based_sentiment_and_event_impact_classifier.md](file:///d:/Stock%20Market/docs/phases/phase_36_llm_based_sentiment_and_event_impact_classifier.md)<br>`docs/phases/phase_36_llm_based_sentiment_and_event_impact_classifier.md` | 3512 | Phase 36: LLM-Based Sentiment & Event Impact Classifier |
| [phase_37_news_+_technical_score_fusion_engine.md](file:///d:/Stock%20Market/docs/phases/phase_37_news_+_technical_score_fusion_engine.md)<br>`docs/phases/phase_37_news_+_technical_score_fusion_engine.md` | 3471 | Phase 37: News + Technical Score Fusion Engine |
| [phase_38_composite_signal_explainer_engine.md](file:///d:/Stock%20Market/docs/phases/phase_38_composite_signal_explainer_engine.md)<br>`docs/phases/phase_38_composite_signal_explainer_engine.md` | 3344 | Phase 38: Composite Signal Explainer Engine |
| [phase_39_machine_learning_model_ranking_and_lifecycle_engine_mlflow.md](file:///d:/Stock%20Market/docs/phases/phase_39_machine_learning_model_ranking_and_lifecycle_engine_mlflow.md)<br>`docs/phases/phase_39_machine_learning_model_ranking_and_lifecycle_engine_mlflow.md` | 3451 | Phase 39: Machine Learning Model Ranking and Lifecycle Engine (MLflow) |
| [phase_40_prometheus_monitoring_encrypted_backups_and_disaster_recovery_rehearsal.md](file:///d:/Stock%20Market/docs/phases/phase_40_prometheus_monitoring_encrypted_backups_and_disaster_recovery_rehearsal.md)<br>`docs/phases/phase_40_prometheus_monitoring_encrypted_backups_and_disaster_recovery_rehearsal.md` | 3480 | Phase 40: Prometheus Monitoring, Encrypted Backups, and Disaster Recovery Rehearsal |
| [phase_45_offline_training_cache_audit_and_readiness_gate.md](file:///d:/Stock%20Market/docs/phases/phase_45_offline_training_cache_audit_and_readiness_gate.md)<br>`docs/phases/phase_45_offline_training_cache_audit_and_readiness_gate.md` | 2078 | Phase 45: Offline Training Cache Audit and Readiness Gate |
| [phase_46_training_cache_canonicalization_and_repair.md](file:///d:/Stock%20Market/docs/phases/phase_46_training_cache_canonicalization_and_repair.md)<br>`docs/phases/phase_46_training_cache_canonicalization_and_repair.md` | 1935 | Phase 46: Training Cache Canonicalization and Repair |
| [stage_10_13_reference.md](file:///d:/Stock%20Market/docs/stage_10_13_reference.md)<br>`docs/stage_10_13_reference.md` | 8641 | Technical Reference: Stages 10 to 13 Code & Function Library |
| [stage_14_reference.md](file:///d:/Stock%20Market/docs/stage_14_reference.md)<br>`docs/stage_14_reference.md` | 1916 | Technical Reference: Stage 14 Training Cache Audit |

## market_ai

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/__init__.py)<br>`market_ai/__init__.py` | 0 | No docstring or main definition found. |

## market_ai/agents

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/agents/__init__.py)<br>`market_ai/agents/__init__.py` | 584 | No docstring or main definition found. |
| [agents.py](file:///d:/Stock%20Market/market_ai/agents/agents.py)<br>`market_ai/agents/agents.py` | 15817 | Remaining agents — lightweight implementations. |
| [decision_agent.py](file:///d:/Stock%20Market/market_ai/agents/decision_agent.py)<br>`market_ai/agents/decision_agent.py` | 11181 | Decision Agent — orchestrates the full prediction pipeline per asset. |
| [market_context_agent.py](file:///d:/Stock%20Market/market_ai/agents/market_context_agent.py)<br>`market_ai/agents/market_context_agent.py` | 4582 | Market Context Agent — provides macro/index context for crypto and India markets. |
| [orchestrator.py](file:///d:/Stock%20Market/market_ai/agents/orchestrator.py)<br>`market_ai/agents/orchestrator.py` | 9495 | Phase 11: Agentic Orchestration with LangGraph. |

## market_ai/automation

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/automation/__init__.py)<br>`market_ai/automation/__init__.py` | 229 | Automation and Bots package. |
| [bot_engine.py](file:///d:/Stock%20Market/market_ai/automation/bot_engine.py)<br>`market_ai/automation/bot_engine.py` | 18859 | Bot Engine for executing and managing trading bots with safety gates. |
| [rule_engine.py](file:///d:/Stock%20Market/market_ai/automation/rule_engine.py)<br>`market_ai/automation/rule_engine.py` | 9326 | Rule Engine for executing no-code automation rules. |

## market_ai/backtesting

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/backtesting/__init__.py)<br>`market_ai/backtesting/__init__.py` | 0 | No docstring or main definition found. |
| [costs.py](file:///d:/Stock%20Market/market_ai/backtesting/costs.py)<br>`market_ai/backtesting/costs.py` | 2470 | Contains definition: class TransactionCosts: |
| [setup_tester.py](file:///d:/Stock%20Market/market_ai/backtesting/setup_tester.py)<br>`market_ai/backtesting/setup_tester.py` | 9698 | Setup Backtesting Engine. |
| [walk_forward.py](file:///d:/Stock%20Market/market_ai/backtesting/walk_forward.py)<br>`market_ai/backtesting/walk_forward.py` | 7380 | Walk-forward backtesting engine. |
| [benchmark.py](file:///d:/Stock%20Market/market_ai/backtesting/benchmark.py)<br>`market_ai/backtesting/benchmark.py` | — | Phase 49 benchmark harness. `BacktestBenchmark` runs available optional engines against a shared OHLCV/signal fixture and records timing plus standardized results. |

## market_ai/forecasting

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/forecasting/__init__.py)<br>`market_ai/forecasting/__init__.py` | — | Phase 50 forecasting package. |

## market_ai/forecasting/adapters

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/forecasting/adapters/__init__.py)<br>`market_ai/forecasting/adapters/__init__.py` | — | Public exports for optional forecasting and feature-extraction adapters. |
| [base.py](file:///d:/Stock%20Market/market_ai/forecasting/adapters/base.py)<br>`market_ai/forecasting/adapters/base.py` | — | Phase 50 base contracts. `ForecastResult`, `EngineAvailability`, forecasting and feature-extraction protocols and fail-closed ABCs. |
| [statsmodels_adapter.py](file:///d:/Stock%20Market/market_ai/forecasting/adapters/statsmodels_adapter.py)<br>`market_ai/forecasting/adapters/statsmodels_adapter.py` | — | Fail-closed ARIMA forecasting adapter for `statsmodels`. |
| [prophet_adapter.py](file:///d:/Stock%20Market/market_ai/forecasting/adapters/prophet_adapter.py)<br>`market_ai/forecasting/adapters/prophet_adapter.py` | — | Fail-closed seasonal forecasting adapter for `prophet`. |
| [tsfresh_adapter.py](file:///d:/Stock%20Market/market_ai/forecasting/adapters/tsfresh_adapter.py)<br>`market_ai/forecasting/adapters/tsfresh_adapter.py` | — | Fail-closed automated feature extraction adapter for `tsfresh`. |
| [registry.py](file:///d:/Stock%20Market/market_ai/forecasting/adapters/registry.py)<br>`market_ai/forecasting/adapters/registry.py` | — | Forecast and feature-extraction registries. Priority: `statsmodels > prophet`; `tsfresh` singleton registry. |

## market_ai/data

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/data/__init__.py)<br>`market_ai/data/__init__.py` | 0 | No docstring or main definition found. |
| [adjustment_engine.py](file:///d:/Stock%20Market/market_ai/data/actions/adjustment_engine.py)<br>`market_ai/data/actions/adjustment_engine.py` | 5813 | Corporate action adjustment engine. |
| [backfill.py](file:///d:/Stock%20Market/market_ai/data/actions/backfill.py)<br>`market_ai/data/actions/backfill.py` | 4207 | No docstring or main definition found. |
| [corporate_action_tracker.py](file:///d:/Stock%20Market/market_ai/data/actions/corporate_action_tracker.py)<br>`market_ai/data/actions/corporate_action_tracker.py` | 3713 | Contains definition: class ActionSchema(BaseModel): |
| [eod_ingestion.py](file:///d:/Stock%20Market/market_ai/data/actions/eod_ingestion.py)<br>`market_ai/data/actions/eod_ingestion.py` | 2327 | No docstring or main definition found. |
| [__init__.py](file:///d:/Stock%20Market/market_ai/data/assets/__init__.py)<br>`market_ai/data/assets/__init__.py` | 0 | No docstring or main definition found. |
| [asset_resolver.py](file:///d:/Stock%20Market/market_ai/data/assets/asset_resolver.py)<br>`market_ai/data/assets/asset_resolver.py` | 2242 | AssetResolver — translates any user-facing symbol into an internal_symbol. |
| [exchange_calendar.py](file:///d:/Stock%20Market/market_ai/data/assets/exchange_calendar.py)<br>`market_ai/data/assets/exchange_calendar.py` | 7117 | Exchange and market calendar utilities. |
| [symbol_registry.py](file:///d:/Stock%20Market/market_ai/data/assets/symbol_registry.py)<br>`market_ai/data/assets/symbol_registry.py` | 9728 | MVP asset definitions — US equities, Indian equities, Indian indices, crypto. |
| [timezone_normalizer.py](file:///d:/Stock%20Market/market_ai/data/assets/timezone_normalizer.py)<br>`market_ai/data/assets/timezone_normalizer.py` | 1346 | Contains definition: def normalize_to_utc(dt: datetime) -> datetime: |
| [blocking_guard.py](file:///d:/Stock%20Market/market_ai/data/blocking_guard.py)<br>`market_ai/data/blocking_guard.py` | 2109 | Contains definition: class SignalBlockedException(Exception): |
| [compliance.py](file:///d:/Stock%20Market/market_ai/data/compliance.py)<br>`market_ai/data/compliance.py` | 1341 | Market Data Compliance Module. |
| [__init__.py](file:///d:/Stock%20Market/market_ai/data/quality/__init__.py)<br>`market_ai/data/quality/__init__.py` | 0 | No docstring or main definition found. |
| [blocking.py](file:///d:/Stock%20Market/market_ai/data/quality/blocking.py)<br>`market_ai/data/quality/blocking.py` | 2945 | Signal Blocking Rules Engine. |
| [live_gate.py](file:///d:/Stock%20Market/market_ai/data/quality/live_gate.py)<br>`market_ai/data/quality/live_gate.py` | 2741 | Live API data-quality gate. |
| [ohlcv_validator.py](file:///d:/Stock%20Market/market_ai/data/quality/ohlcv_validator.py)<br>`market_ai/data/quality/ohlcv_validator.py` | 7729 | OHLCV data quality validator. |
| [__init__.py](file:///d:/Stock%20Market/market_ai/data/sources/__init__.py)<br>`market_ai/data/sources/__init__.py` | 0 | No docstring or main definition found. |
| [angel_smartapi_client.py](file:///d:/Stock%20Market/market_ai/data/sources/angel_smartapi_client.py)<br>`market_ai/data/sources/angel_smartapi_client.py` | 3276 | Angel One SmartAPI client stub. |
| [bse_bhavcopy_client.py](file:///d:/Stock%20Market/market_ai/data/sources/bse_bhavcopy_client.py)<br>`market_ai/data/sources/bse_bhavcopy_client.py` | 4428 | BSE Bhavcopy client — downloads end-of-day bhavcopy CSV from BSE India |
| [ccxt_client.py](file:///d:/Stock%20Market/market_ai/data/sources/ccxt_client.py)<br>`market_ai/data/sources/ccxt_client.py` | 4142 | CCXT crypto data client. |
| [coingecko_client.py](file:///d:/Stock%20Market/market_ai/data/sources/coingecko_client.py)<br>`market_ai/data/sources/coingecko_client.py` | 3455 | CoinGecko metadata client. |
| [nse_reports_client.py](file:///d:/Stock%20Market/market_ai/data/sources/nse_reports_client.py)<br>`market_ai/data/sources/nse_reports_client.py` | 2811 | NSE unofficial reports client stub. |
| [rate_limit_manager.py](file:///d:/Stock%20Market/market_ai/data/sources/rate_limit_manager.py)<br>`market_ai/data/sources/rate_limit_manager.py` | 4196 | Shared rate-limit manager for all data source clients. |
| [source_router.py](file:///d:/Stock%20Market/market_ai/data/sources/source_router.py)<br>`market_ai/data/sources/source_router.py` | 6545 | Source router — unified dispatch by asset_type. |
| [yahoo_client.py](file:///d:/Stock%20Market/market_ai/data/sources/yahoo_client.py)<br>`market_ai/data/sources/yahoo_client.py` | 3075 | Yahoo Finance / yfinance data client. |
| [zerodha_client.py](file:///d:/Stock%20Market/market_ai/data/sources/zerodha_client.py)<br>`market_ai/data/sources/zerodha_client.py` | 2863 | Zerodha Kite Connect client stub. |
| [provider_catalog.py](file:///d:/Stock%20Market/market_ai/data/sources/provider_catalog.py)<br>`market_ai/data/sources/provider_catalog.py` | — | Phase 47 multi-source provider catalog. `ToolSpec` dataclass, `PROVIDER_CATALOG` registry of 40+ tools with market/phase metadata, `check_provider_availability()` for runtime import checks. |
| [training_audit.py](file:///d:/Stock%20Market/market_ai/data/training_audit.py)<br>`market_ai/data/training_audit.py` | 12344 | Offline training-cache quality audits. |
| [training_store.py](file:///d:/Stock%20Market/market_ai/data/training_store.py)<br>`market_ai/data/training_store.py` | 13372 | Contains definition: def canonicalize_timestamp_for_timeframe(timestamp, timeframe: str) -> pd.Timestamp: |
| [validation.py](file:///d:/Stock%20Market/market_ai/data/validation.py)<br>`market_ai/data/validation.py` | 4069 | Contains definition: def validate_ohlcv_quality(ohlcv: pd.DataFrame, symbol: Optional[str] = None) -> dict: |

## market_ai/db

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/db/__init__.py)<br>`market_ai/db/__init__.py` | 0 | No docstring or main definition found. |
| [base.py](file:///d:/Stock%20Market/market_ai/db/base.py)<br>`market_ai/db/base.py` | 200 | Contains definition: class Base(DeclarativeBase): |
| [models.py](file:///d:/Stock%20Market/market_ai/db/models.py)<br>`market_ai/db/models.py` | 30257 | SQLAlchemy ORM models for all core tables. |
| [session.py](file:///d:/Stock%20Market/market_ai/db/session.py)<br>`market_ai/db/session.py` | 773 | Contains definition: class_=AsyncSession, |

## market_ai/features

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/features/__init__.py)<br>`market_ai/features/__init__.py` | 0 | No docstring or main definition found. |
| [advanced_patterns.py](file:///d:/Stock%20Market/market_ai/features/advanced_patterns.py)<br>`market_ai/features/advanced_patterns.py` | 7933 | Contains definition: def detect_advanced_patterns( |
| [candlestick_detectors.py](file:///d:/Stock%20Market/market_ai/features/candlestick_detectors.py)<br>`market_ai/features/candlestick_detectors.py` | 4291 | Contains definition: def detect_single_candlestick(ohlcv: pd.DataFrame, symbol: Optional[str] = None) -> List[dict]: |
| [candlestick_multi_detectors.py](file:///d:/Stock%20Market/market_ai/features/candlestick_multi_detectors.py)<br>`market_ai/features/candlestick_multi_detectors.py` | 5214 | Contains definition: def detect_multi_candlestick(ohlcv: pd.DataFrame, symbol: Optional[str] = None) -> List[dict]: |
| [continuations.py](file:///d:/Stock%20Market/market_ai/features/continuations.py)<br>`market_ai/features/continuations.py` | 7509 | Contains definition: def detect_continuations( |
| [double_reversals.py](file:///d:/Stock%20Market/market_ai/features/double_reversals.py)<br>`market_ai/features/double_reversals.py` | 6458 | Contains definition: def detect_double_reversals( |
| [feature_builder.py](file:///d:/Stock%20Market/market_ai/features/feature_builder.py)<br>`market_ai/features/feature_builder.py` | 6989 | Feature builder — orchestrates technical, macro, and sentiment features |
| [feature_precalculator.py](file:///d:/Stock%20Market/market_ai/features/feature_precalculator.py)<br>`market_ai/features/feature_precalculator.py` | 4157 | No docstring or main definition found. |
| [moving_averages.py](file:///d:/Stock%20Market/market_ai/features/moving_averages.py)<br>`market_ai/features/moving_averages.py` | 1369 | Contains definition: def compute_moving_averages(prices: pd.Series, period: int, exponential: bool = False, symbol: Optional[str] = None) -> pd.Series: |
| [patterns.py](file:///d:/Stock%20Market/market_ai/features/patterns.py)<br>`market_ai/features/patterns.py` | 8333 | Technical Pattern Recognition Engine. |
| [swing_detector.py](file:///d:/Stock%20Market/market_ai/features/swing_detector.py)<br>`market_ai/features/swing_detector.py` | 4857 | Contains definition: def detect_swing_points(ohlcv: pd.DataFrame, window: int = 5, atr_factor: float = 1.5) -> pd.DataFrame: |
| [technical.py](file:///d:/Stock%20Market/market_ai/features/technical.py)<br>`market_ai/features/technical.py` | 8169 | Technical indicators builder using pandas-ta-classic. |
| [trend_volume.py](file:///d:/Stock%20Market/market_ai/features/trend_volume.py)<br>`market_ai/features/trend_volume.py` | 6075 | Contains definition: def compute_adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14, symbol: Optional[str] = None) -> pd.DataFrame: |
| [volatility_oscillators.py](file:///d:/Stock%20Market/market_ai/features/volatility_oscillators.py)<br>`market_ai/features/volatility_oscillators.py` | 3985 | Contains definition: def compute_rsi(prices: pd.Series, period: int = 14, symbol: Optional[str] = None) -> pd.Series: |

## market_ai/research

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/research/__init__.py)<br>`market_ai/research/__init__.py` | — | Phase 50 ML research profile package. |

## market_ai/research/adapters

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/research/adapters/__init__.py)<br>`market_ai/research/adapters/__init__.py` | — | Public exports for optional ML research adapters. |
| [base.py](file:///d:/Stock%20Market/market_ai/research/adapters/base.py)<br>`market_ai/research/adapters/base.py` | — | Phase 50 research contracts. `ResearchResult`, `EngineAvailability`, research protocol and fail-closed ABC. |
| [mlfinlab_adapter.py](file:///d:/Stock%20Market/market_ai/research/adapters/mlfinlab_adapter.py)<br>`market_ai/research/adapters/mlfinlab_adapter.py` | — | Fail-closed research adapter for `mlfinlab`-gated experiments. |
| [pycaret_adapter.py](file:///d:/Stock%20Market/market_ai/research/adapters/pycaret_adapter.py)<br>`market_ai/research/adapters/pycaret_adapter.py` | — | Fail-closed low-code experiment adapter for `pycaret`. |
| [registry.py](file:///d:/Stock%20Market/market_ai/research/adapters/registry.py)<br>`market_ai/research/adapters/registry.py` | — | Research engine registry. Priority: `mlfinlab > pycaret`. |

## market_ai/models

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/models/__init__.py)<br>`market_ai/models/__init__.py` | 0 | No docstring or main definition found. |
| [ann_model.py](file:///d:/Stock%20Market/market_ai/models/ann_model.py)<br>`market_ai/models/ann_model.py` | 6302 | ANN (Artificial Neural Network) model — feedforward MLP. |
| [catboost_model.py](file:///d:/Stock%20Market/market_ai/models/catboost_model.py)<br>`market_ai/models/catboost_model.py` | 8261 | CatBoost baseline model. |
| [cnn_bilstm.py](file:///d:/Stock%20Market/market_ai/models/cnn_bilstm.py)<br>`market_ai/models/cnn_bilstm.py` | 9496 | CNN-BiLSTM model — Phase 6 deep learning model. |
| [cnn_lstm_model.py](file:///d:/Stock%20Market/market_ai/models/cnn_lstm_model.py)<br>`market_ai/models/cnn_lstm_model.py` | 7525 | CNN-LSTM hybrid model — convolutional feature extraction + LSTM memory. |
| [cnn_model.py](file:///d:/Stock%20Market/market_ai/models/cnn_model.py)<br>`market_ai/models/cnn_model.py` | 7255 | CNN-1D model — 1D Convolutional Neural Network for time series. |
| [lgbm_model.py](file:///d:/Stock%20Market/market_ai/models/lgbm_model.py)<br>`market_ai/models/lgbm_model.py` | 9580 | LightGBM baseline model. |
| [lstm_model.py](file:///d:/Stock%20Market/market_ai/models/lstm_model.py)<br>`market_ai/models/lstm_model.py` | 7020 | Vanilla LSTM model — standard recurrent neural network. |
| [random_forest_model.py](file:///d:/Stock%20Market/market_ai/models/random_forest_model.py)<br>`market_ai/models/random_forest_model.py` | 6834 | Random Forest baseline model. |
| [stacking_model.py](file:///d:/Stock%20Market/market_ai/models/stacking_model.py)<br>`market_ai/models/stacking_model.py` | 6364 | Stacking Meta-Learner — ensemble_v2. |
| [tft_model.py](file:///d:/Stock%20Market/market_ai/models/tft_model.py)<br>`market_ai/models/tft_model.py` | 8816 | Temporal Fusion Transformer (TFT) model — attention-based deep learning. |
| [transformer_model.py](file:///d:/Stock%20Market/market_ai/models/transformer_model.py)<br>`market_ai/models/transformer_model.py` | 8711 | Transformer Encoder model — pure self-attention for time series. |
| [xgboost_model.py](file:///d:/Stock%20Market/market_ai/models/xgboost_model.py)<br>`market_ai/models/xgboost_model.py` | 9644 | XGBoost baseline model. |

## market_ai/monitoring

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/monitoring/__init__.py)<br>`market_ai/monitoring/__init__.py` | 0 | No docstring or main definition found. |
| [drift.py](file:///d:/Stock%20Market/market_ai/monitoring/drift.py)<br>`market_ai/monitoring/drift.py` | 5774 | Feature drift detection — PSI and KL divergence. |

## market_ai/news

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [classifier.py](file:///d:/Stock%20Market/market_ai/news/classifier.py)<br>`market_ai/news/classifier.py` | 4976 | Contains definition: class NewsClassifier: |
| [processor.py](file:///d:/Stock%20Market/market_ai/news/processor.py)<br>`market_ai/news/processor.py` | 2627 | Contains definition: class NewsProcessor: |

## market_ai/notifications

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [notifier.py](file:///d:/Stock%20Market/market_ai/notifications/notifier.py)<br>`market_ai/notifications/notifier.py` | 2989 | Contains definition: class SignalNotifier: |

## market_ai/playbooks

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [setups.py](file:///d:/Stock%20Market/market_ai/playbooks/setups.py)<br>`market_ai/playbooks/setups.py` | 11276 | Contains definition: class AnishStylePlaybooks: |

## market_ai/reporting

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [generator.py](file:///d:/Stock%20Market/market_ai/reporting/generator.py)<br>`market_ai/reporting/generator.py` | 28523 | Contains definition: class ReportGenerator: |

## market_ai/reports

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [report_generator.py](file:///d:/Stock%20Market/market_ai/reports/report_generator.py)<br>`market_ai/reports/report_generator.py` | 7973 | Contains definition: class ReportGenerator: |

## market_ai/risk

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/risk/__init__.py)<br>`market_ai/risk/__init__.py` | 0 | No docstring or main definition found. |
| [profile_engine.py](file:///d:/Stock%20Market/market_ai/risk/profile_engine.py)<br>`market_ai/risk/profile_engine.py` | 4530 | LOW_RISK profile engine for paper-trading and automation safety. |
| [risk_manager.py](file:///d:/Stock%20Market/market_ai/risk/risk_manager.py)<br>`market_ai/risk/risk_manager.py` | 7866 | Risk Manager — per-asset-type rejection rules. |
| [setup_validator.py](file:///d:/Stock%20Market/market_ai/risk/setup_validator.py)<br>`market_ai/risk/setup_validator.py` | 6536 | Setup Risk Validator. |

## market_ai/security

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [audit_logger.py](file:///d:/Stock%20Market/market_ai/security/audit_logger.py)<br>`market_ai/security/audit_logger.py` | 1886 | No docstring or main definition found. |
| [auth.py](file:///d:/Stock%20Market/market_ai/security/auth.py)<br>`market_ai/security/auth.py` | 5829 | Authentication and Authorization module using JWT and Passlib. |
| [ssl_verifier.py](file:///d:/Stock%20Market/market_ai/security/ssl_verifier.py)<br>`market_ai/security/ssl_verifier.py` | 1094 | Contains definition: def verify_ssl_config() -> bool: |
| [ssrf.py](file:///d:/Stock%20Market/market_ai/security/ssrf.py)<br>`market_ai/security/ssrf.py` | 4785 | SSRF (Server-Side Request Forgery) protection utility. |

## market_ai/sentiment

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/sentiment/__init__.py)<br>`market_ai/sentiment/__init__.py` | 0 | No docstring or main definition found. |
| [finbert.py](file:///d:/Stock%20Market/market_ai/sentiment/finbert.py)<br>`market_ai/sentiment/finbert.py` | 13463 | FinBERT headline sentiment analyser. |

## market_ai/signals

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/signals/__init__.py)<br>`market_ai/signals/__init__.py` | 300 | Signal Generation package — Phase 8. |
| [contract.py](file:///d:/Stock%20Market/market_ai/signals/contract.py)<br>`market_ai/signals/contract.py` | 2729 | Canonical signal contract shared by APIs, bots, reports, and UI. |
| [rejection_rules.py](file:///d:/Stock%20Market/market_ai/signals/rejection_rules.py)<br>`market_ai/signals/rejection_rules.py` | 12223 | Signal Rejection Rules — Phase 8 (Section 21.3 of the TODO checklist). |
| [score_engine.py](file:///d:/Stock%20Market/market_ai/signals/score_engine.py)<br>`market_ai/signals/score_engine.py` | 28641 | Signal Score Engine — Phase 8. |
| [signal_builder.py](file:///d:/Stock%20Market/market_ai/signals/signal_builder.py)<br>`market_ai/signals/signal_builder.py` | 17577 | Signal Builder — Phase 8. |

## market_ai/strategies

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [news_integrator.py](file:///d:/Stock%20Market/market_ai/strategies/news_integrator.py)<br>`market_ai/strategies/news_integrator.py` | 5187 | News + Technical Integration Engine. |
| [setup_engine.py](file:///d:/Stock%20Market/market_ai/strategies/setup_engine.py)<br>`market_ai/strategies/setup_engine.py` | 8552 | Trading Setup Playbook Engine. |

## market_ai/storage

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/storage/__init__.py)<br>`market_ai/storage/__init__.py` | — | Top-level package init for the optional storage tier. |

## market_ai/storage/adapters

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/storage/adapters/__init__.py)<br>`market_ai/storage/adapters/__init__.py` | — | Package exports: `AdapterAvailability`, `DuckDBAdapter`, `OptionalStorageAdapter`, `ParquetExporter`, `StorageAdapter`. |
| [base.py](file:///d:/Stock%20Market/market_ai/storage/adapters/base.py)<br>`market_ai/storage/adapters/base.py` | — | `AdapterAvailability` frozen dataclass; `StorageAdapter` `@runtime_checkable` Protocol; `OptionalStorageAdapter` ABC with fail-closed `require_available()`, index round-trip helpers. |
| [duckdb_adapter.py](file:///d:/Stock%20Market/market_ai/storage/adapters/duckdb_adapter.py)<br>`market_ai/storage/adapters/duckdb_adapter.py` | — | Phase 48 DuckDB read/write adapter. Fail-closed when `duckdb` is not installed. SQL injection protection via double-quote identifier escaping. |
| [parquet_exporter.py](file:///d:/Stock%20Market/market_ai/storage/adapters/parquet_exporter.py)<br>`market_ai/storage/adapters/parquet_exporter.py` | — | Phase 48 Parquet file export/import adapter. Available if either `pyarrow` or `fastparquet` is installed (`any()` check). |

## market_ai/ta

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/ta/__init__.py)<br>`market_ai/ta/__init__.py` | — | TA engine plugin registry package exports. |
| [registry.py](file:///d:/Stock%20Market/market_ai/ta/registry.py)<br>`market_ai/ta/registry.py` | — | Phase 49 `TAEngineRegistry`: priority-ordered resolution (talib > pandas_ta > pandas_ta_classic), `get_default_registry()`, `availability_report()`. |

## market_ai/ta/adapters

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/ta/adapters/__init__.py)<br>`market_ai/ta/adapters/__init__.py` | — | Adapter subpackage exports: `EngineAvailability`, `TAEngineAdapter`, `OptionalTAEngineAdapter`, `PandasTAClassicAdapter`, `PandasTAAdapter`, `TALibAdapter`. |
| [base.py](file:///d:/Stock%20Market/market_ai/ta/adapters/base.py)<br>`market_ai/ta/adapters/base.py` | — | `EngineAvailability` dataclass; `TAEngineAdapter` `@runtime_checkable` Protocol (ema, sma, rsi, bbands, atr, macd); `OptionalTAEngineAdapter` ABC with fail-closed `require_available()`. |
| [pandas_ta_classic_adapter.py](file:///d:/Stock%20Market/market_ai/ta/adapters/pandas_ta_classic_adapter.py)<br>`market_ai/ta/adapters/pandas_ta_classic_adapter.py` | — | Adapter wrapping `pandas_ta_classic` (current project default). |
| [pandas_ta_adapter.py](file:///d:/Stock%20Market/market_ai/ta/adapters/pandas_ta_adapter.py)<br>`market_ai/ta/adapters/pandas_ta_adapter.py` | — | Adapter wrapping the `pandas_ta` community fork. Normalises column naming to the shared tuple contract. |
| [talib_adapter.py](file:///d:/Stock%20Market/market_ai/ta/adapters/talib_adapter.py)<br>`market_ai/ta/adapters/talib_adapter.py` | — | Adapter wrapping the optional TA-Lib C extension. Fail-closed when `talib` is not installed. |

## market_ai/visualization

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/visualization/__init__.py)<br>`market_ai/visualization/__init__.py` | — | Phase 50 visualization profile package. |

## market_ai/visualization/adapters

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/market_ai/visualization/adapters/__init__.py)<br>`market_ai/visualization/adapters/__init__.py` | — | Public exports for optional visualization backend adapters. |
| [base.py](file:///d:/Stock%20Market/market_ai/visualization/adapters/base.py)<br>`market_ai/visualization/adapters/base.py` | — | Phase 50 visualization contracts. `VisualizationAdapter` protocol and fail-closed ABC. |
| [plotly_adapter.py](file:///d:/Stock%20Market/market_ai/visualization/adapters/plotly_adapter.py)<br>`market_ai/visualization/adapters/plotly_adapter.py` | — | Interactive Plotly figures for candlestick, line, and bar views. |
| [bokeh_adapter.py](file:///d:/Stock%20Market/market_ai/visualization/adapters/bokeh_adapter.py)<br>`market_ai/visualization/adapters/bokeh_adapter.py` | — | Bokeh figure backend for chart rendering. |
| [dash_adapter.py](file:///d:/Stock%20Market/market_ai/visualization/adapters/dash_adapter.py)<br>`market_ai/visualization/adapters/dash_adapter.py` | — | Dash application wrapper around Plotly charts. |
| [streamlit_adapter.py](file:///d:/Stock%20Market/market_ai/visualization/adapters/streamlit_adapter.py)<br>`market_ai/visualization/adapters/streamlit_adapter.py` | — | Streamlit descriptor adapter for script-context rendering. |
| [panel_adapter.py](file:///d:/Stock%20Market/market_ai/visualization/adapters/panel_adapter.py)<br>`market_ai/visualization/adapters/panel_adapter.py` | — | Panel pane backend for composable analytical layouts. |
| [registry.py](file:///d:/Stock%20Market/market_ai/visualization/adapters/registry.py)<br>`market_ai/visualization/adapters/registry.py` | — | Visualization backend registry. Priority: `plotly > bokeh > dash > streamlit > panel`. |

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [dashboard_provider.yml](file:///d:/Stock%20Market/monitoring/grafana/provisioning/dashboards/dashboard_provider.yml)<br>`monitoring/grafana/provisioning/dashboards/dashboard_provider.yml` | 214 | No specific description available. |
| [prometheus.yml](file:///d:/Stock%20Market/monitoring/grafana/provisioning/datasources/prometheus.yml)<br>`monitoring/grafana/provisioning/datasources/prometheus.yml` | 179 | No specific description available. |
| [prometheus.yml](file:///d:/Stock%20Market/monitoring/prometheus.yml)<br>`monitoring/prometheus.yml` | 159 | No specific description available. |

## scratch

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [alias_documents.py](file:///d:/Stock%20Market/scratch/alias_documents.py)<br>`scratch/alias_documents.py` | 10030 | Contains definition: def build_project_file_index(): |
| [analyze_project_files.py](file:///d:/Stock%20Market/scratch/analyze_project_files.py)<br>`scratch/analyze_project_files.py` | 2959 | Contains definition: def get_docstring(filepath): |
| [generate_project_directory_map.py](file:///d:/Stock%20Market/scratch/generate_project_directory_map.py)<br>`scratch/generate_project_directory_map.py` | 3754 | Contains definition: def load_analysis_data(): |
| [list_tables.py](file:///d:/Stock%20Market/scratch/list_tables.py)<br>`scratch/list_tables.py` | 986 | No docstring or main definition found. |
| [mock_server.py](file:///d:/Stock%20Market/scratch/mock_server.py)<br>`scratch/mock_server.py` | 53552 | Contains definition: class DecisionRequest(BaseModel): |
| [test_yahoo_api.py](file:///d:/Stock%20Market/scratch/test_yahoo_api.py)<br>`scratch/test_yahoo_api.py` | 881 | No docstring or main definition found. |

## scripts

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [audit_training_cache.py](file:///d:/Stock%20Market/scripts/audit_training_cache.py)<br>`scripts/audit_training_cache.py` | 4315 | Contains definition: def _resolve_symbols(raw_symbols: str) -> list[str]: |
| [backfill_ohlcv.py](file:///d:/Stock%20Market/scripts/backfill_ohlcv.py)<br>`scripts/backfill_ohlcv.py` | 7078 | Backfill script — fetches historical OHLCV bars and writes them to the DB. |
| [benchmark_latency.py](file:///d:/Stock%20Market/scripts/benchmark_latency.py)<br>`scripts/benchmark_latency.py` | 2016 | No docstring or main definition found. |
| [create_admin.py](file:///d:/Stock%20Market/scripts/create_admin.py)<br>`scripts/create_admin.py` | 1586 | Script to create the initial administrative user. |
| [db_backup.py](file:///d:/Stock%20Market/scripts/db_backup.py)<br>`scripts/db_backup.py` | 6746 | Database Backup Script — pg_dump, Gzip, AES Encryption, SHA256 Checksum, MinIO Upload, & Retention. |
| [db_restore.py](file:///d:/Stock%20Market/scripts/db_restore.py)<br>`scripts/db_restore.py` | 6688 | Database Restore Script — Download, Decrypt, Checksum Validate, Decompress, Restore, and Audit. |
| [download_training_data.py](file:///d:/Stock%20Market/scripts/download_training_data.py)<br>`scripts/download_training_data.py` | 3114 | Contains definition: def sync_single(store, symbol, tf, days): |
| [project_health.py](file:///d:/Stock%20Market/scripts/project_health.py)<br>`scripts/project_health.py` | 11493 | Local quality gate runner for StockAI. |
| [repair_training_cache.py](file:///d:/Stock%20Market/scripts/repair_training_cache.py)<br>`scripts/repair_training_cache.py` | 4039 | Contains definition: def _resolve_symbols(raw_symbols: str) -> list[str]: |
| [seed_assets.py](file:///d:/Stock%20Market/scripts/seed_assets.py)<br>`scripts/seed_assets.py` | 2782 | Seed script — inserts all known assets from symbol_registry.py into the DB. |
| [seed_compliance_sources.py](file:///d:/Stock%20Market/scripts/seed_compliance_sources.py)<br>`scripts/seed_compliance_sources.py` | 2068 | Seed script to populate the company_sources table with approved market data vendors. |
| [stress_test_concurrency.py](file:///d:/Stock%20Market/scripts/stress_test_concurrency.py)<br>`scripts/stress_test_concurrency.py` | 2241 | No docstring or main definition found. |
| [sync_latest_macro_news.py](file:///d:/Stock%20Market/scripts/sync_latest_macro_news.py)<br>`scripts/sync_latest_macro_news.py` | 8888 | Synchronization script to fetch, classify, and store the latest stock, economic, |

## services

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/services/__init__.py)<br>`services/__init__.py` | 0 | No docstring or main definition found. |
| [add_columns.py](file:///d:/Stock%20Market/services/add_columns.py)<br>`services/add_columns.py` | 592 | No docstring or main definition found. |
| [create_bucket.py](file:///d:/Stock%20Market/services/create_bucket.py)<br>`services/create_bucket.py` | 1195 | Contains definition: def create_bucket(): |
| [heal_database.py](file:///d:/Stock%20Market/services/heal_database.py)<br>`services/heal_database.py` | 1409 | No docstring or main definition found. |
| [list_tables.py](file:///d:/Stock%20Market/services/list_tables.py)<br>`services/list_tables.py` | 1172 | No docstring or main definition found. |
| [list_users.py](file:///d:/Stock%20Market/services/list_users.py)<br>`services/list_users.py` | 525 | No docstring or main definition found. |
| [test_module_multi.py](file:///d:/Stock%20Market/services/test_module_multi.py)<br>`services/test_module_multi.py` | 16798 | Multi-Asset and Multi-Algorithm Evaluation Runner. |

## services/api

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/services/api/__init__.py)<br>`services/api/__init__.py` | 0 | No docstring or main definition found. |
| [main.py](file:///d:/Stock%20Market/services/api/main.py)<br>`services/api/main.py` | 6896 | FastAPI application entry point. |
| [__init__.py](file:///d:/Stock%20Market/services/api/routers/__init__.py)<br>`services/api/routers/__init__.py` | 0 | No docstring or main definition found. |
| [alerts.py](file:///d:/Stock%20Market/services/api/routers/alerts.py)<br>`services/api/routers/alerts.py` | 2099 | Contains definition: class AlertCreate(BaseModel): |
| [assets.py](file:///d:/Stock%20Market/services/api/routers/assets.py)<br>`services/api/routers/assets.py` | 18210 | Assets router — register and search assets. |
| [audit.py](file:///d:/Stock%20Market/services/api/routers/audit.py)<br>`services/api/routers/audit.py` | 3362 | Audit router — query data lineage. |
| [auth.py](file:///d:/Stock%20Market/services/api/routers/auth.py)<br>`services/api/routers/auth.py` | 2342 | Authentication router for issuing JWT tokens. |
| [automation.py](file:///d:/Stock%20Market/services/api/routers/automation.py)<br>`services/api/routers/automation.py` | 14248 | Automation & Bots Router. |
| [backtest.py](file:///d:/Stock%20Market/services/api/routers/backtest.py)<br>`services/api/routers/backtest.py` | 4158 | Backtesting router. |
| [features.py](file:///d:/Stock%20Market/services/api/routers/features.py)<br>`services/api/routers/features.py` | 5640 | Features router. |
| [governance.py](file:///d:/Stock%20Market/services/api/routers/governance.py)<br>`services/api/routers/governance.py` | 6327 | Contains definition: class GovernanceRequestCreate(BaseModel): |
| [ingest.py](file:///d:/Stock%20Market/services/api/routers/ingest.py)<br>`services/api/routers/ingest.py` | 8365 | Ingest router — trigger data ingestion for US equities, Indian equities, and crypto. |
| [models.py](file:///d:/Stock%20Market/services/api/routers/models.py)<br>`services/api/routers/models.py` | 14689 | Models router. |
| [paper_trades.py](file:///d:/Stock%20Market/services/api/routers/paper_trades.py)<br>`services/api/routers/paper_trades.py` | 16689 | Contains definition: class PaperTradeSummary(BaseModel): |
| [portfolio.py](file:///d:/Stock%20Market/services/api/routers/portfolio.py)<br>`services/api/routers/portfolio.py` | 2555 | Portfolio and Watchlist router. |
| [predictions.py](file:///d:/Stock%20Market/services/api/routers/predictions.py)<br>`services/api/routers/predictions.py` | 3412 | Predictions router. |
| [reasoning.py](file:///d:/Stock%20Market/services/api/routers/reasoning.py)<br>`services/api/routers/reasoning.py` | 4343 | Reasoning router — unified agent decision endpoint. |
| [reports.py](file:///d:/Stock%20Market/services/api/routers/reports.py)<br>`services/api/routers/reports.py` | 5855 | No docstring or main definition found. |
| [sentiment.py](file:///d:/Stock%20Market/services/api/routers/sentiment.py)<br>`services/api/routers/sentiment.py` | 5538 | Sentiment router — enriched sentiment analysis with impact highlighting. |
| [setups.py](file:///d:/Stock%20Market/services/api/routers/setups.py)<br>`services/api/routers/setups.py` | 3536 | Trading Setups Router — Phase 33. |
| [signals.py](file:///d:/Stock%20Market/services/api/routers/signals.py)<br>`services/api/routers/signals.py` | 9214 | Signals router — Phase 8. |
| [system.py](file:///d:/Stock%20Market/services/api/routers/system.py)<br>`services/api/routers/system.py` | 7261 | System and Health routers. |

## services/nginx

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [generate_certs.py](file:///d:/Stock%20Market/services/nginx/generate_certs.py)<br>`services/nginx/generate_certs.py` | 2538 | Contains definition: def generate_self_signed_cert(cert_dir: str): |

## services/worker

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/services/worker/__init__.py)<br>`services/worker/__init__.py` | 0 | No docstring or main definition found. |
| [celery_app.py](file:///d:/Stock%20Market/services/worker/celery_app.py)<br>`services/worker/celery_app.py` | 4822 | Celery application factory. |
| [__init__.py](file:///d:/Stock%20Market/services/worker/tasks/__init__.py)<br>`services/worker/tasks/__init__.py` | 0 | No docstring or main definition found. |
| [auto_trader.py](file:///d:/Stock%20Market/services/worker/tasks/auto_trader.py)<br>`services/worker/tasks/auto_trader.py` | 11697 | Auto Paper Trading Bot — Celery periodic task. |
| [check_drift.py](file:///d:/Stock%20Market/services/worker/tasks/check_drift.py)<br>`services/worker/tasks/check_drift.py` | 2533 | Celery task: daily feature drift check across all active assets. |
| [corporate_actions.py](file:///d:/Stock%20Market/services/worker/tasks/corporate_actions.py)<br>`services/worker/tasks/corporate_actions.py` | 1197 | Celery task: Process pending corporate actions. |
| [find_setups.py](file:///d:/Stock%20Market/services/worker/tasks/find_setups.py)<br>`services/worker/tasks/find_setups.py` | 833 | Celery task: Find trading setups. |
| [generate_reports.py](file:///d:/Stock%20Market/services/worker/tasks/generate_reports.py)<br>`services/worker/tasks/generate_reports.py` | 1001 | Contains definition: def generate_daily_report_task() -> dict: |
| [generate_signals.py](file:///d:/Stock%20Market/services/worker/tasks/generate_signals.py)<br>`services/worker/tasks/generate_signals.py` | 3395 | Celery task: daily signal generation for all active assets. |
| [ingest_crypto.py](file:///d:/Stock%20Market/services/worker/tasks/ingest_crypto.py)<br>`services/worker/tasks/ingest_crypto.py` | 5316 | Celery task: ingest all crypto OHLCV bars via CCXT. |
| [ingest_indian_equities.py](file:///d:/Stock%20Market/services/worker/tasks/ingest_indian_equities.py)<br>`services/worker/tasks/ingest_indian_equities.py` | 5492 | Celery task: ingest all Indian equity OHLCV bars. |
| [ingest_news.py](file:///d:/Stock%20Market/services/worker/tasks/ingest_news.py)<br>`services/worker/tasks/ingest_news.py` | 3553 | Celery task for ingesting news and creating NewsEvent records. |
| [ingest_us_equities.py](file:///d:/Stock%20Market/services/worker/tasks/ingest_us_equities.py)<br>`services/worker/tasks/ingest_us_equities.py` | 5669 | Celery task: ingest all US equity OHLCV bars. |
| [maintenance.py](file:///d:/Stock%20Market/services/worker/tasks/maintenance.py)<br>`services/worker/tasks/maintenance.py` | 1598 | Maintenance tasks for the StockAI platform. |
| [training.py](file:///d:/Stock%20Market/services/worker/tasks/training.py)<br>`services/worker/tasks/training.py` | 5603 | Automated model retraining tasks. |
| [validate_india_eod.py](file:///d:/Stock%20Market/services/worker/tasks/validate_india_eod.py)<br>`services/worker/tasks/validate_india_eod.py` | 3801 | Celery task: validate Indian equity EOD prices against BSE bhavcopy. |

## tests

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/tests/__init__.py)<br>`tests/__init__.py` | 0 | No docstring or main definition found. |
| [conftest.py](file:///d:/Stock%20Market/tests/conftest.py)<br>`tests/conftest.py` | 1340 | Root test conftest. |

## tests/integration

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/tests/integration/__init__.py)<br>`tests/integration/__init__.py` | 0 | No docstring or main definition found. |
| [conftest.py](file:///d:/Stock%20Market/tests/integration/conftest.py)<br>`tests/integration/conftest.py` | 4018 | Shared fixtures for integration tests. |
| [test_e2e_trading_flow.py](file:///d:/Stock%20Market/tests/integration/test_e2e_trading_flow.py)<br>`tests/integration/test_e2e_trading_flow.py` | 6993 | Contains definition: def mock_asset_and_bars(): |
| [test_ingest_api.py](file:///d:/Stock%20Market/tests/integration/test_ingest_api.py)<br>`tests/integration/test_ingest_api.py` | 1658 | Integration tests — ingest API endpoints. |
| [test_reasoning_api.py](file:///d:/Stock%20Market/tests/integration/test_reasoning_api.py)<br>`tests/integration/test_reasoning_api.py` | 3257 | Integration tests — reasoning/decision API endpoints. |

## tests/integration_live

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/tests/integration_live/__init__.py)<br>`tests/integration_live/__init__.py` | 1 | No docstring or main definition found. |
| [test_full_stack_pipeline.py](file:///d:/Stock%20Market/tests/integration_live/test_full_stack_pipeline.py)<br>`tests/integration_live/test_full_stack_pipeline.py` | 6894 | No docstring or main definition found. |

## tests/unit

| File Path | Size (Bytes) | Description & Role in Architecture |
| :--- | :--- | :--- |
| [__init__.py](file:///d:/Stock%20Market/tests/unit/__init__.py)<br>`tests/unit/__init__.py` | 0 | No docstring or main definition found. |
| [test_adjustment_engine.py](file:///d:/Stock%20Market/tests/unit/test_adjustment_engine.py)<br>`tests/unit/test_adjustment_engine.py` | 1539 | Unit tests for the corporate actions adjustment engine. |
| [test_agents.py](file:///d:/Stock%20Market/tests/unit/test_agents.py)<br>`tests/unit/test_agents.py` | 10829 | Unit tests for agent classes in market_ai/agents/agents.py. |
| [test_asset_resolver.py](file:///d:/Stock%20Market/tests/unit/test_asset_resolver.py)<br>`tests/unit/test_asset_resolver.py` | 1951 | Unit tests — asset resolver. |
| [test_auth.py](file:///d:/Stock%20Market/tests/unit/test_auth.py)<br>`tests/unit/test_auth.py` | 860 | Unit tests for the authentication and authorization module. |
| [test_automation_bots.py](file:///d:/Stock%20Market/tests/unit/test_automation_bots.py)<br>`tests/unit/test_automation_bots.py` | 13876 | Unit tests for Automation Rules, Bots, Safety Limits, and Router endpoints. |
| [test_automation_rule_safety.py](file:///d:/Stock%20Market/tests/unit/test_automation_rule_safety.py)<br>`tests/unit/test_automation_rule_safety.py` | 1489 | No docstring or main definition found. |
| [test_celery_tasks.py](file:///d:/Stock%20Market/tests/unit/test_celery_tasks.py)<br>`tests/unit/test_celery_tasks.py` | 8161 | Unit tests — Celery task modules. |
| [test_compliance.py](file:///d:/Stock%20Market/tests/unit/test_compliance.py)<br>`tests/unit/test_compliance.py` | 1908 | Unit tests for the Market Data Compliance Module. |
| [test_decision_agent.py](file:///d:/Stock%20Market/tests/unit/test_decision_agent.py)<br>`tests/unit/test_decision_agent.py` | 4156 | Unit tests for DecisionAgent in market_ai/agents/decision_agent.py. |
| [test_disaster_recovery.py](file:///d:/Stock%20Market/tests/unit/test_disaster_recovery.py)<br>`tests/unit/test_disaster_recovery.py` | 2153 | Contains definition: def test_key_derivation_and_symmetric_encryption(): |
| [test_drift_detector.py](file:///d:/Stock%20Market/tests/unit/test_drift_detector.py)<br>`tests/unit/test_drift_detector.py` | 2918 | Unit tests for DriftDetector in market_ai/monitoring/drift.py. |
| [test_governance.py](file:///d:/Stock%20Market/tests/unit/test_governance.py)<br>`tests/unit/test_governance.py` | 3273 | Contains definition: def mock_admin_user(): |
| [test_live_quality_gate.py](file:///d:/Stock%20Market/tests/unit/test_live_quality_gate.py)<br>`tests/unit/test_live_quality_gate.py` | 1260 | No docstring or main definition found. |
| [test_model_governance.py](file:///d:/Stock%20Market/tests/unit/test_model_governance.py)<br>`tests/unit/test_model_governance.py` | 3235 | No docstring or main definition found. |
| [test_model_inference.py](file:///d:/Stock%20Market/tests/unit/test_model_inference.py)<br>`tests/unit/test_model_inference.py` | 2119 | Contains definition: def sample_feature_df(): |
| [test_new_models.py](file:///d:/Stock%20Market/tests/unit/test_new_models.py)<br>`tests/unit/test_new_models.py` | 12634 | Unit tests for newly added model families: |
| [test_news_ingestion.py](file:///d:/Stock%20Market/tests/unit/test_news_ingestion.py)<br>`tests/unit/test_news_ingestion.py` | 2621 | Unit tests for the news ingestion pipeline. |
| [test_news_integrator.py](file:///d:/Stock%20Market/tests/unit/test_news_integrator.py)<br>`tests/unit/test_news_integrator.py` | 2995 | Unit tests for the SetupNewsIntegrator. |
| [test_phase_01.py](file:///d:/Stock%20Market/tests/unit/test_phase_01.py)<br>`tests/unit/test_phase_01.py` | 2674 | Contains definition: def test_docker_compose_network_isolation(): |
| [test_phase_02.py](file:///d:/Stock%20Market/tests/unit/test_phase_02.py)<br>`tests/unit/test_phase_02.py` | 2330 | Contains definition: def test_settings_default_values(): |
| [test_phase_03.py](file:///d:/Stock%20Market/tests/unit/test_phase_03.py)<br>`tests/unit/test_phase_03.py` | 3781 | Contains definition: def test_password_hashing_and_verification(): |
| [test_phase_04.py](file:///d:/Stock%20Market/tests/unit/test_phase_04.py)<br>`tests/unit/test_phase_04.py` | 1493 | Contains definition: def test_verify_ssl_config_returns_true(): |
| [test_phase_05.py](file:///d:/Stock%20Market/tests/unit/test_phase_05.py)<br>`tests/unit/test_phase_05.py` | 3797 | Contains definition: class CaptureHandler(logging.Handler): |
| [test_phase_06.py](file:///d:/Stock%20Market/tests/unit/test_phase_06.py)<br>`tests/unit/test_phase_06.py` | 2134 | Contains definition: def test_is_trading_day_weekends(): |
| [test_phase_07.py](file:///d:/Stock%20Market/tests/unit/test_phase_07.py)<br>`tests/unit/test_phase_07.py` | 2263 | Contains definition: def test_normalize_to_utc_naive(): |
| [test_phase_08.py](file:///d:/Stock%20Market/tests/unit/test_phase_08.py)<br>`tests/unit/test_phase_08.py` | 2401 | Contains definition: def test_sqlalchemy_schema_integrity_and_uniqueness(): |
| [test_phase_09.py](file:///d:/Stock%20Market/tests/unit/test_phase_09.py)<br>`tests/unit/test_phase_09.py` | 2185 | No docstring or main definition found. |
| [test_phase_10.py](file:///d:/Stock%20Market/tests/unit/test_phase_10.py)<br>`tests/unit/test_phase_10.py` | 3455 | No docstring or main definition found. |
| [test_phase_11.py](file:///d:/Stock%20Market/tests/unit/test_phase_11.py)<br>`tests/unit/test_phase_11.py` | 3461 | No docstring or main definition found. |
| [test_phase_12.py](file:///d:/Stock%20Market/tests/unit/test_phase_12.py)<br>`tests/unit/test_phase_12.py` | 2205 | No docstring or main definition found. |
| [test_phase_13.py](file:///d:/Stock%20Market/tests/unit/test_phase_13.py)<br>`tests/unit/test_phase_13.py` | 1418 | Contains definition: def test_compute_moving_averages_constant_sma(): |
| [test_phase_14.py](file:///d:/Stock%20Market/tests/unit/test_phase_14.py)<br>`tests/unit/test_phase_14.py` | 2248 | Contains definition: def test_compute_rsi_extreme_inputs(): |
| [test_phase_15.py](file:///d:/Stock%20Market/tests/unit/test_phase_15.py)<br>`tests/unit/test_phase_15.py` | 1802 | Contains definition: def test_compute_obv_accumulation_depletion(): |
| [test_phase_16.py](file:///d:/Stock%20Market/tests/unit/test_phase_16.py)<br>`tests/unit/test_phase_16.py` | 3875 | No docstring or main definition found. |
| [test_phase_17.py](file:///d:/Stock%20Market/tests/unit/test_phase_17.py)<br>`tests/unit/test_phase_17.py` | 2464 | Contains definition: def test_validate_ohlcv_invalid_price_range(): |
| [test_phase_18.py](file:///d:/Stock%20Market/tests/unit/test_phase_18.py)<br>`tests/unit/test_phase_18.py` | 2079 | No docstring or main definition found. |
| [test_phase_19.py](file:///d:/Stock%20Market/tests/unit/test_phase_19.py)<br>`tests/unit/test_phase_19.py` | 1905 | Contains definition: def test_detect_single_candlestick_hammer_success(): |
| [test_phase_20.py](file:///d:/Stock%20Market/tests/unit/test_phase_20.py)<br>`tests/unit/test_phase_20.py` | 2019 | Contains definition: def test_detect_multi_candlestick_bullish_engulfing(): |
| [test_phase_21.py](file:///d:/Stock%20Market/tests/unit/test_phase_21.py)<br>`tests/unit/test_phase_21.py` | 2041 | Contains definition: def test_detect_swing_points_success(): |
| [test_phase_22.py](file:///d:/Stock%20Market/tests/unit/test_phase_22.py)<br>`tests/unit/test_phase_22.py` | 2940 | Contains definition: def test_detect_double_reversals_double_top_forming(): |
| [test_phase_23.py](file:///d:/Stock%20Market/tests/unit/test_phase_23.py)<br>`tests/unit/test_phase_23.py` | 2863 | Contains definition: def test_detect_continuations_symmetrical_triangle_success(): |
| [test_phase_24.py](file:///d:/Stock%20Market/tests/unit/test_phase_24.py)<br>`tests/unit/test_phase_24.py` | 2954 | Contains definition: def test_detect_advanced_patterns_head_and_shoulders_forming(): |
| [test_phase_25.py](file:///d:/Stock%20Market/tests/unit/test_phase_25.py)<br>`tests/unit/test_phase_25.py` | 2289 | No docstring or main definition found. |
| [test_phase_26_27.py](file:///d:/Stock%20Market/tests/unit/test_phase_26_27.py)<br>`tests/unit/test_phase_26_27.py` | 3396 | Contains definition: def test_anish_double_bottom_setup(): |
| [test_phase_28_29.py](file:///d:/Stock%20Market/tests/unit/test_phase_28_29.py)<br>`tests/unit/test_phase_28_29.py` | 2084 | No docstring or main definition found. |
| [test_phase_33.py](file:///d:/Stock%20Market/tests/unit/test_phase_33.py)<br>`tests/unit/test_phase_33.py` | 1729 | Contains definition: def client(): |
| [test_phase_34_36.py](file:///d:/Stock%20Market/tests/unit/test_phase_34_36.py)<br>`tests/unit/test_phase_34_36.py` | 2988 | Contains definition: def news_xml(): |
| [test_phase_37_38.py](file:///d:/Stock%20Market/tests/unit/test_phase_37_38.py)<br>`tests/unit/test_phase_37_38.py` | 2130 | No docstring or main definition found. |
| [test_phase_39_40.py](file:///d:/Stock%20Market/tests/unit/test_phase_39_40.py)<br>`tests/unit/test_phase_39_40.py` | 1940 | No docstring or main definition found. |
| [test_phase_44.py](file:///d:/Stock%20Market/tests/unit/test_phase_44.py)<br>`tests/unit/test_phase_44.py` | 921 | Contains definition: def temp_training_db(tmp_path): |
| [test_phase_45.py](file:///d:/Stock%20Market/tests/unit/test_phase_45.py)<br>`tests/unit/test_phase_45.py` | 3956 | Contains definition: def _ohlcv_frame(index, *, high=102.0, low=99.0, volume=1000.0): |
| [test_phase_46.py](file:///d:/Stock%20Market/tests/unit/test_phase_46.py)<br>`tests/unit/test_phase_46.py` | 2610 | Contains definition: def test_training_store_canonicalizes_daily_timestamp_on_save(tmp_path): |
| [test_project_health.py](file:///d:/Stock%20Market/tests/unit/test_project_health.py)<br>`tests/unit/test_project_health.py` | 6976 | Contains definition: def _successful_runner(command): |
| [test_reporting.py](file:///d:/Stock%20Market/tests/unit/test_reporting.py)<br>`tests/unit/test_reporting.py` | 3250 | No docstring or main definition found. |
| [test_risk_profile_engine.py](file:///d:/Stock%20Market/tests/unit/test_risk_profile_engine.py)<br>`tests/unit/test_risk_profile_engine.py` | 1455 | Contains definition: def test_low_risk_approves_pass_signal_inside_limits(): |
| [test_score_engine_contract.py](file:///d:/Stock%20Market/tests/unit/test_score_engine_contract.py)<br>`tests/unit/test_score_engine_contract.py` | 1298 | Contains definition: def test_score_bundle_confidence_and_direction(): |
| [test_setup_backtester.py](file:///d:/Stock%20Market/tests/unit/test_setup_backtester.py)<br>`tests/unit/test_setup_backtester.py` | 3536 | Unit tests for SetupBacktester. |
| [test_setup_engine.py](file:///d:/Stock%20Market/tests/unit/test_setup_engine.py)<br>`tests/unit/test_setup_engine.py` | 3402 | Unit tests for the trading setup engine. |
| [test_setup_validator.py](file:///d:/Stock%20Market/tests/unit/test_setup_validator.py)<br>`tests/unit/test_setup_validator.py` | 2548 | Unit tests for the setup risk validator. |
| [test_signal_contract.py](file:///d:/Stock%20Market/tests/unit/test_signal_contract.py)<br>`tests/unit/test_signal_contract.py` | 1070 | Contains definition: def test_signal_contract_normalizes_legacy_values(): |
| [test_signal_generation.py](file:///d:/Stock%20Market/tests/unit/test_signal_generation.py)<br>`tests/unit/test_signal_generation.py` | 3547 | No docstring or main definition found. |
| [test_source_router_contract.py](file:///d:/Stock%20Market/tests/unit/test_source_router_contract.py)<br>`tests/unit/test_source_router_contract.py` | 1635 | Contains definition: def test_source_router_testing_fixture(monkeypatch): |
| [test_ssrf_protection.py](file:///d:/Stock%20Market/tests/unit/test_ssrf_protection.py)<br>`tests/unit/test_ssrf_protection.py` | 2677 | Unit tests for SSRF protection utilities. |
| [test_technical_indicators.py](file:///d:/Stock%20Market/tests/unit/test_technical_indicators.py)<br>`tests/unit/test_technical_indicators.py` | 3772 | Unit tests — technical indicator computation. |
| [test_walk_forward_engine.py](file:///d:/Stock%20Market/tests/unit/test_walk_forward_engine.py)<br>`tests/unit/test_walk_forward_engine.py` | 1177 | Contains definition: class StubModel: |
| [test_phase_47_provider_catalog.py](file:///d:/Stock%20Market/tests/unit/test_phase_47_provider_catalog.py)<br>`tests/unit/test_phase_47_provider_catalog.py` | — | Phase 47 unit tests: provider catalog integrity, availability reporting, capability matrix. |
| [test_training_store_storage_adapters.py](file:///d:/Stock%20Market/tests/unit/test_training_store_storage_adapters.py)<br>`tests/unit/test_training_store_storage_adapters.py` | — | Phase 48 unit tests: `TrainingDataStore` opt-in Parquet/DuckDB adapter seam. |
| [test_training_audit_storage_adapters.py](file:///d:/Stock%20Market/tests/unit/test_training_audit_storage_adapters.py)<br>`tests/unit/test_training_audit_storage_adapters.py` | — | Phase 48 unit tests: `TrainingCacheAuditor` snapshot audit helpers. |
| [test_audit_training_cache_script.py](file:///d:/Stock%20Market/tests/unit/test_audit_training_cache_script.py)<br>`tests/unit/test_audit_training_cache_script.py` | — | Phase 48 unit tests: `scripts/audit_training_cache.py` `--snapshot-backend` orchestration. |
| [storage/__init__.py](file:///d:/Stock%20Market/tests/unit/storage/__init__.py)<br>`tests/unit/storage/__init__.py` | 0 | Storage adapter test package. |
| [storage/test_adapter_contract.py](file:///d:/Stock%20Market/tests/unit/storage/test_adapter_contract.py)<br>`tests/unit/storage/test_adapter_contract.py` | — | Phase 48 contract tests: fail-closed behaviour and availability reporting for DuckDB and Parquet adapters. |
| [storage/test_parquet_roundtrip.py](file:///d:/Stock%20Market/tests/unit/storage/test_parquet_roundtrip.py)<br>`tests/unit/storage/test_parquet_roundtrip.py` | — | Phase 48 roundtrip tests: row-count, schema, timezone, ordering fidelity for Parquet exporter. |
| [ta/__init__.py](file:///d:/Stock%20Market/tests/unit/ta/__init__.py)<br>`tests/unit/ta/__init__.py` | 0 | TA engine adapter test package. |
| [ta/test_ta_engine_contract.py](file:///d:/Stock%20Market/tests/unit/ta/test_ta_engine_contract.py)<br>`tests/unit/ta/test_ta_engine_contract.py` | — | Phase 49 contract tests: fail-closed behaviour, priority resolution, named engine lookup, availability report for TA engine registry. |
| [ta/test_indicator_parity.py](file:///d:/Stock%20Market/tests/unit/ta/test_indicator_parity.py)<br>`tests/unit/ta/test_indicator_parity.py` | — | Phase 49 gate tests: EMA and RSI parity checks across optional TA engines with graceful skips when dependencies are absent. |
| [backtesting/__init__.py](file:///d:/Stock%20Market/tests/unit/backtesting/__init__.py)<br>`tests/unit/backtesting/__init__.py` | 0 | Backtesting adapter test package. |
| [backtesting/test_backtest_engine_contract.py](file:///d:/Stock%20Market/tests/unit/backtesting/test_backtest_engine_contract.py)<br>`tests/unit/backtesting/test_backtest_engine_contract.py` | — | Phase 49 contract tests for optional backtesting adapters and priority resolution. |
| [backtesting/test_benchmark_harness.py](file:///d:/Stock%20Market/tests/unit/backtesting/test_benchmark_harness.py)<br>`tests/unit/backtesting/test_benchmark_harness.py` | — | Phase 49 benchmark harness and consistency gate tests. |
| [forecasting/__init__.py](file:///d:/Stock%20Market/tests/unit/forecasting/__init__.py)<br>`tests/unit/forecasting/__init__.py` | 0 | Forecasting adapter test package. |
| [forecasting/test_forecasting_adapter_contract.py](file:///d:/Stock%20Market/tests/unit/forecasting/test_forecasting_adapter_contract.py)<br>`tests/unit/forecasting/test_forecasting_adapter_contract.py` | — | Phase 50 contract tests for fail-closed forecasting and feature-extraction registries and adapters. |
| [research/__init__.py](file:///d:/Stock%20Market/tests/unit/research/__init__.py)<br>`tests/unit/research/__init__.py` | 0 | ML research adapter test package. |
| [research/test_research_adapter_contract.py](file:///d:/Stock%20Market/tests/unit/research/test_research_adapter_contract.py)<br>`tests/unit/research/test_research_adapter_contract.py` | — | Phase 50 contract tests for fail-closed ML research adapters and registry priority. |
| [visualization/__init__.py](file:///d:/Stock%20Market/tests/unit/visualization/__init__.py)<br>`tests/unit/visualization/__init__.py` | 0 | Visualization adapter test package. |
| [visualization/test_visualization_adapter_contract.py](file:///d:/Stock%20Market/tests/unit/visualization/test_visualization_adapter_contract.py)<br>`tests/unit/visualization/test_visualization_adapter_contract.py` | — | Phase 50 compatibility tests for optional visualization backend adapters and registry behaviour. |