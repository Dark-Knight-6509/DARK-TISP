"""Central configuration, loaded from environment / .env file."""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings. Values come from environment variables prefixed
    with ``DARKTISP_`` or from a local ``.env`` file."""

    model_config = SettingsConfigDict(
        env_prefix="DARKTISP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Core
    env: str = "development"
    host: str = "0.0.0.0"
    port: int = 8080
    org_name: str = "DARK-TISP-Demo"
    org_id: str = "DEMO"

    # Database
    database_url: str = "sqlite:///./darktisp.db"

    # Security
    jwt_secret: str = "dev-only-insecure-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    require_mfa: bool = True
    force_https: bool = False
    # base64-encoded 32-byte key for AES-256-GCM. Empty => auto-dev key.
    data_encryption_key: str = ""

    # Sharing / trust
    default_tlp: str = "amber"
    default_trust_score: int = 50

    @property
    def is_production(self) -> bool:
        return self.env.lower() in {"prod", "production"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
