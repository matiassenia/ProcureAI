from functools import lru_cache
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: str = (
        "postgresql+psycopg://procureai:local-demo-password@127.0.0.1:5433/procureai?connect_timeout=5"
    )
    demo_fixtures_enabled: bool = True
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    storage_backend: Literal["local", "s3"] = "local"
    local_storage_path: Path = Path(".local/documents")
    max_document_bytes: int = Field(default=5 * 1024 * 1024, ge=1, le=20 * 1024 * 1024)
    max_document_pages: int = Field(default=50, ge=1, le=200)
    max_document_chars: int = Field(default=60000, ge=100, le=200000)
    s3_endpoint_url: str = "http://127.0.0.1:9000"
    s3_bucket: str = "procureai-documents"
    s3_region: str = "us-east-1"
    s3_access_key: SecretStr = SecretStr("procureai-local")
    s3_secret_key: SecretStr = SecretStr("local-minio-password")
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-4.1-mini"
    llm_timeout_seconds: int = Field(default=20, ge=1, le=120)
    llm_max_tokens: int = Field(default=4096, ge=256, le=16000)
    llm_max_retries: int = Field(default=2, ge=0, le=3)
    llm_input_usd_per_million: Decimal | None = Field(default=None, ge=0, allow_inf_nan=False, max_digits=24, decimal_places=8)
    llm_output_usd_per_million: Decimal | None = Field(default=None, ge=0, allow_inf_nan=False, max_digits=24, decimal_places=8)
    langfuse_enabled: bool = False
    langfuse_base_url: str = "http://127.0.0.1:3000"
    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None

    @field_validator("llm_input_usd_per_million", "llm_output_usd_per_million", mode="before")
    @classmethod
    def optional_prices(cls, value):
        if value == "":
            return None
        if isinstance(value, (float, bool)):
            raise ValueError("Las tarifas deben ser cadenas decimales, nunca float")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
