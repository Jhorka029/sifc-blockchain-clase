from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SIFC Blockcerts API"
    app_env: Literal["development", "test", "production"] = "development"
    app_debug: bool = False
    blockcerts_workspace: Path = Path("./data/work")
    sqlite_path: Path = Path("./data/sqlite/blockcerts.sqlite3")
    api_key: SecretStr | None = None
    issuance_mode: Literal["prepare", "mockchain", "bitcoin_testnet"] = "prepare"
    issuer_name: str = Field(
        default="Unidad de Formación Continua - Universidad Nacional de San Martín",
        min_length=1, max_length=200,
    )
    issuer_profile_url: AnyHttpUrl = "https://sifc.solanoafk.com/blockcerts/issuer-testnet.json"
    issuer_verification_method: str | None = None
    issuer_config_path: Path | None = None
    worker_enabled: bool = True
    worker_poll_seconds: float = Field(default=1, ge=0.05, le=60)
    issuer_timeout_seconds: int = Field(default=300, ge=5, le=1800)
    confirmation_poll_seconds: int = Field(default=30, ge=1, le=3600)
    minimum_confirmations: int = Field(default=1, ge=1, le=100)

    @property
    def verification_method(self) -> str:
        return self.issuer_verification_method or f"{self.issuer_profile_url}#key-1"


@lru_cache
def get_settings() -> Settings:
    return Settings()
