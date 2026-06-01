from __future__ import annotations

from functools import lru_cache
from typing import Literal, Set

import logging as _logging

from pydantic import Field, field_validator, model_validator

_logger = _logging.getLogger(__name__)
from pydantic_settings import BaseSettings, SettingsConfigDict


AssetType = Literal["equity_us", "equity_india", "crypto", "index", "forex", "commodity"]
DataSource = Literal[
    "yfinance",
    "stooq",
    "ccxt",
    "coingecko",
    "bse_bhavcopy",
    "alpha_vantage",
    "finnhub",
    "polygon",
    "tiingo",
    "twelvedata",
    "eodhd",
    "alpaca",
    "ibkr",
    "nsetools",
    "indian_stock_market",
    "angel",
    "zerodha",
    "nse_unofficial",
]
DataLicenseMode = Literal["internal", "licensed"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_env: str = "local"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # PostgreSQL
    postgres_user: str = "stockai"
    postgres_password: str = "stockai"
    postgres_db: str = "stockai"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379

    # MinIO
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minio"
    minio_secret_key: str = "minio123"
    minio_bucket: str = "stockai-artifacts"

    # MLflow
    mlflow_tracking_uri: str = "http://localhost:5001"

    # Optional API keys
    alpha_vantage_api_key: str = ""
    finnhub_api_key: str = ""
    polygon_api_key: str = ""
    tiingo_api_key: str = ""
    twelvedata_api_key: str = ""
    eodhd_api_key: str = ""
    alpaca_api_key: str = ""
    alpaca_secret_key: str = ""
    ibkr_account_id: str = ""
    fred_api_key: str = ""

    # Angel One SmartAPI (optional)
    angel_client_id: str = ""
    angel_api_key: str = ""
    angel_totp_secret: str = ""
    angel_mpin: str = ""  # Trading MPIN required for session auth

    # Zerodha Kite Connect (optional, paid)
    zerodha_api_key: str = ""
    zerodha_api_secret: str = ""
    zerodha_access_token: str = ""

    # Notifications
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    webhook_url: str = ""

    # CoinGecko
    coingecko_api_key: str = ""

    # Data source defaults
    default_us_source: DataSource = "yfinance"
    default_india_source: DataSource = "yfinance"
    default_crypto_source: DataSource = "ccxt"
    default_crypto_exchange: str = "binance"

    # Safety gates - live-capable but fail-closed by default.
    enable_live_trading: bool = False
    enable_paper_trading: bool = True
    enable_real_money_trading: bool = False
    enable_auto_order: bool = False
    live_trading_environment_confirmed: bool = False
    live_trading_kill_switch: bool = True
    live_broker_adapter: str = "none"

    # Security
    secret_key: str = ""  # Must be set via SECRET_KEY env var; required in production
    access_token_expire_minutes: int = 60
    backup_encryption_key: str = ""
    news_domain_allowlist_raw: str = Field(
        default="nseindia.com,bseindia.com,moneycontrol.com,finance.yahoo.com,coingecko.com",
        validation_alias="NEWS_DOMAIN_ALLOWLIST",
    )
    cors_allowed_origins_raw: str = Field(
        default="http://localhost:3005",
        validation_alias="CORS_ALLOWED_ORIGINS",
    )

    # Data governance
    data_license_mode: DataLicenseMode = "internal"
    market_calendar_timezone: str = "Asia/Kolkata"
    use_synthetic_data: bool = False  # Enable only in CI/test — never in production

    @field_validator("enable_real_money_trading", mode="before")
    @classmethod
    def block_real_money(cls, v: bool) -> bool:
        """Parse the real-money flag; runtime validation enforces the guard set."""
        return str(v).lower() in ("true", "1", "yes")

    @field_validator("enable_auto_order", mode="before")
    @classmethod
    def block_auto_order(cls, v: bool) -> bool:
        """Parse the auto-order flag; runtime validation enforces the guard set."""
        return str(v).lower() in ("true", "1", "yes")

    @model_validator(mode="after")
    def validate_secret_key(self) -> "Settings":
        _KNOWN_WEAK = "super_secret_dev_key_for_jwt"
        _DEV_FALLBACK = "dev-only-insecure-key-change-before-any-deployment"
        if not self.secret_key or self.secret_key == _KNOWN_WEAK:
            if self.app_env == "production":
                raise ValueError(
                    "SECRET_KEY must be explicitly set in production environments. "
                    "Generate a secure key with: python -c \"import secrets; print(secrets.token_hex(32))\""
                )
            _logger.warning(
                "SECRET_KEY is not set or uses the insecure default — JWT signing is unsafe. "
                "Set SECRET_KEY in your .env file before deploying to production."
            )
            # PyJWT rejects empty keys; use a non-empty dev fallback so JWT ops don't crash.
            if not self.secret_key:
                self.secret_key = _DEV_FALLBACK
        return self

    @property
    def news_domain_allowlist(self) -> Set[str]:
        return {d.strip() for d in self.news_domain_allowlist_raw.split(",") if d.strip()}

    @property
    def cors_allowed_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins_raw.split(",") if o.strip()]

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def database_url_sync(self) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        return f"redis://{self.redis_host}:{self.redis_port}/0"


def validate_safety_gates(settings: Settings) -> None:
    """Enforce fail-closed live trading guardrails at runtime."""
    if settings.enable_real_money_trading:
        missing = []
        if not settings.enable_live_trading:
            missing.append("ENABLE_LIVE_TRADING=true")
        if settings.live_trading_kill_switch:
            missing.append("LIVE_TRADING_KILL_SWITCH=false")
        if not settings.live_trading_environment_confirmed:
            missing.append("LIVE_TRADING_ENVIRONMENT_CONFIRMED=true")
        if settings.live_broker_adapter == "none":
            missing.append("LIVE_BROKER_ADAPTER")
        if missing:
            raise ValueError(
                "ENABLE_REAL_MONEY_TRADING requires live trading guardrails: "
                + ", ".join(missing)
            )
    if settings.enable_auto_order:
        if not settings.enable_real_money_trading:
            raise ValueError("ENABLE_AUTO_ORDER requires ENABLE_REAL_MONEY_TRADING=true.")
        if settings.live_trading_kill_switch:
            raise ValueError("ENABLE_AUTO_ORDER requires LIVE_TRADING_KILL_SWITCH=false.")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    validate_safety_gates(settings)
    return settings

