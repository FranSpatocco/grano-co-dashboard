"""Configuración centralizada, leída de variables de entorno (y .env en local)."""

from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    environment: str = "development"
    database_url: str
    timezone: str = "America/Argentina/Buenos_Aires"

    # Auth
    jwt_secret: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = Field(default=60, ge=1, le=60 * 24 * 7)
    admin_username: str = "admin"
    admin_password_hash: str  # hash bcrypt; ver scripts/generate_secrets.py
    viewer_username: str | None = None
    viewer_password_hash: str | None = None
    public_read: bool = True  # catálogo (productos/categorías) legible sin token

    # CORS: lista separada por comas. Vacío = ningún origen cross-site permitido.
    cors_origins: Annotated[list[str], NoDecode] = []

    # Rate limiting (sintaxis de "limits": "100/minute")
    rate_limit_enabled: bool = True
    rate_limit_default: str = "120/minute"
    rate_limit_login: str = "5/minute"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @field_validator("cors_origins")
    @classmethod
    def _no_wildcard_in_prod(cls, v):
        if "*" in v:
            raise ValueError("CORS_ORIGINS no admite '*'; listá los orígenes explícitos")
        return v

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
