from functools import lru_cache
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: str = (
        "postgresql+psycopg://procureai:local-demo-password@127.0.0.1:5433/procureai?connect_timeout=5"
    )
    demo_fixtures_enabled: bool = True
    demo_delivery_enabled: bool = False
    environment: Literal["development", "production"] = "development"
    session_cookie_secure: bool = False
    session_ttl_seconds: int = Field(default=28800, ge=60, le=86400)
    login_max_attempts: int = Field(default=5, ge=2, le=20)
    rate_limit_per_minute: int = Field(default=300, ge=10, le=10000)
    otel_enabled: bool = False
    otel_endpoint: str = "http://127.0.0.1:4318"
    llm_max_calls_per_analysis: int = Field(default=30, ge=0, le=100)
    llm_max_input_chars: int = Field(default=60000, ge=100, le=200000)
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    storage_backend: Literal["local", "s3"] = "local"
    local_storage_path: Path = Path(".local/documents")
    max_document_bytes: int = Field(default=5 * 1024 * 1024, ge=1, le=20 * 1024 * 1024)
    max_document_pages: int = Field(default=50, ge=1, le=200)
    max_document_chars: int = Field(default=60000, ge=100, le=200000)
    async_processing: bool = True
    worker_lease_seconds: int = Field(default=120, ge=30, le=600)
    worker_max_attempts: int = Field(default=3, ge=1, le=5)
    ocr_enabled: bool = True
    ocr_language: str = Field(default="spa+eng", pattern=r"^[a-z+]{3,20}$")
    ocr_dpi: int = Field(default=150, ge=72, le=300)
    ocr_max_pixels: int = Field(default=12000000, ge=10000, le=25000000)
    ocr_page_timeout: int = Field(default=20, ge=1, le=60)
    parser_timeout: int = Field(default=120, ge=1, le=300)
    parser_memory_mb: int = Field(default=768, ge=256, le=2048)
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
    llm_max_concurrency: int = Field(default=2, ge=1, le=16)
    llm_run_max_calls: int = Field(default=12, ge=1, le=100)
    llm_run_max_tokens: int = Field(default=120000, ge=1, le=2000000)
    llm_run_max_cost_usd: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False, max_digits=24, decimal_places=8)
    quality_results_path: Path = Path(".local/quality")
    llm_input_usd_per_million: Decimal | None = Field(default=None, ge=0, allow_inf_nan=False, max_digits=24, decimal_places=8)
    llm_output_usd_per_million: Decimal | None = Field(default=None, ge=0, allow_inf_nan=False, max_digits=24, decimal_places=8)
    langfuse_enabled: bool = False
    langfuse_base_url: str = "http://127.0.0.1:3000"
    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None

    @model_validator(mode="after")
    def secure_production(self):
        if "*" in self.cors_origins:
            raise ValueError("CORS requiere orígenes explícitos")
        if self.environment == "production":
            if not self.session_cookie_secure or any(not origin.startswith("https://") for origin in self.cors_origins):
                raise ValueError("Producción requiere cookies Secure y orígenes HTTPS")
            if "local-demo-password" in self.database_url:
                raise ValueError("Producción requiere DATABASE_URL explícita sin credenciales de demo")
        return self

    @field_validator("llm_input_usd_per_million", "llm_output_usd_per_million", "llm_run_max_cost_usd", mode="before")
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
