from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Twiggy Genie"
    environment: str = "development"
    debug: bool = False

    # Primary production database is PostgreSQL:
    # postgresql+psycopg://twiggy:twiggy@localhost:5432/twiggy_genie
    database_url: str = f"sqlite:///{(BACKEND_ROOT / 'twiggy_genie.db').as_posix()}"

    # JWT / Auth
    jwt_secret_key: str = "change-me-in-production-twiggy-genie-2026-secret-key"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24  # 24h for app sessions
    eval_token_expire_minutes: int = 60 * 12  # 12h for eval bearer tokens

    # Commerce rules
    confirmation_ttl_seconds: int = 600  # 10 minutes
    high_value_threshold_inr: int = 2000
    max_delivery_distance_km: float = 30.0
    delivery_base_fee_inr: int = 29
    delivery_per_km_inr: int = 6
    free_delivery_threshold_inr: int = 499
    gst_rate: float = 0.05
    platform_fee_inr: int = 5
    # Persistent order lifecycle auto-progression interval (seconds per stage)
    order_stage_interval_seconds: int = 45
    auto_progress_orders: bool = True

    # Gemini AI
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    # Shared request-level throttling (safety margin below 15 RPM Free Tier)
    gemini_rpm_limit: int = 12
    gemini_max_retries: int = 4
    gemini_retry_base_seconds: float = 5.0
    # Optional explicit pricing per 1M tokens for eval cost tracking (USD)
    gemini_input_cost_per_million: float = 0.15
    gemini_output_cost_per_million: float = 0.60

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Dataset path
    dataset_dir: str = str(PROJECT_ROOT / "dataset" / "twiggy_genie_v1")

    # Public backend URL (for MCP / docs display)
    public_api_url: str = "http://localhost:8000"

    # Frontend App URL (used in transactional emails)
    app_url: str = "http://localhost:5173"

    # Email Delivery (Resend preferred; SMTP supported as alternative)
    resend_api_key: str = ""
    email_from: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True

    # Password Reset / OTP Security
    otp_expire_minutes: int = 5
    reset_token_expire_minutes: int = 10
    otp_max_attempts: int = 5
    otp_resend_cooldown_seconds: int = 60
    otp_max_requests_per_hour: int = 5

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_database_url(self) -> str:
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg://", 1)
        elif url.startswith("postgresql://") and "+psycopg" not in url and "+asyncpg" not in url:
            url = url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url


@lru_cache()
def get_settings() -> Settings:
    return Settings()
