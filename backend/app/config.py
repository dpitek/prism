"""
config.py — Single source of truth for all settings.
All values come from environment variables. No hardcoded secrets. Ever.
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_env: str = "development"
    app_secret_key: str
    log_level: str = "INFO"

    # Database
    database_url: str

    # Encryption (tokens at rest)
    encryption_key: str

    # API auth
    api_key: str

    # Admin UI credentials
    admin_username: str = "admin"
    admin_password: str

    # CORS — stored as raw string, parsed by cors_origins property
    allowed_origins: str = "http://localhost:3000"

    @property
    def cors_origins(self) -> list[str]:
        v = self.allowed_origins.strip()
        if v.startswith("["):
            import json
            return json.loads(v)
        return [o.strip() for o in v.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()
