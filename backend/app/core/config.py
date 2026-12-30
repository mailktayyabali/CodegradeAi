from functools import lru_cache
from urllib.parse import quote_plus

from pydantic import model_validator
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

    database_url: str = ""
    postgres_host: str = ""
    postgres_port: int = 5432
    postgres_user: str = "codegrade"
    postgres_password: str = ""
    postgres_db: str = "codegrade"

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
    smtp_from_email: str = "noreply@codegrade.dev"
    smtp_from_name: str = "CodeGrade AI"

    admin_email: str = "admin@codegrade.dev"
    admin_password: str = ""

    llm_provider: str = "mock"
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    llm_timeout_seconds: float = 15.0
    llm_max_retries: int = 2
    ai_hint_max_per_problem: int = 2

    cors_origins: str = "http://localhost:3000"

    @model_validator(mode="after")
    def assemble_database_url(self) -> "Settings":
        """Build database_url from POSTGRES_* fields unless explicitly overridden."""
        if self.database_url:
            return self
        if self.postgres_host:
            user = quote_plus(self.postgres_user)
            password = quote_plus(self.postgres_password)
            self.database_url = (
                f"postgresql+psycopg://{user}:{password}@"
                f"{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
            )
            return self
        self.database_url = (
            "postgresql+psycopg://codegrade:change_me_db_password@localhost:5432/codegrade"
        )
        return self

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
