from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_base_url: str = "http://localhost:3000"

    database_url: str = "postgresql+psycopg://codegrade:change_me_db_password@localhost:5432/codegrade"
    redis_url: str = "redis://localhost:6379/0"
    runner_url: str = "http://localhost:8001"
    runner_internal_token: str = ""
    worker_concurrency: int = 4
    judge_max_retries: int = 3
    judge_stuck_timeout_seconds: int = 120

    session_secret: str = "dev-only-insecure-change-me"
    session_cookie_name: str = "cg_session"
    cookie_secure: bool = False
    session_ttl_hours: int = 24
    max_login_attempts: int = 5
    lockout_minutes: int = 15

    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = False
    smtp_from_email: str = "noreply@codegrade.local"
    smtp_from_name: str = "CodeGrade AI"

    admin_email: str = "admin@codegrade.local"
    admin_password: str = ""

    cors_origins: str = "http://localhost:3000"

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
