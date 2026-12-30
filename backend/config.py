"""All settings come from environment variables (or .env for local runs)."""

from decimal import Decimal
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

from backend.validation.gstin import is_valid_gstin


class ConfigError(RuntimeError):
    """Raised when a required setting is missing or invalid."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_host: str = Field(min_length=1)
    postgres_port: int = Field(ge=1, le=65535)
    postgres_user: str = Field(min_length=1)
    postgres_password: SecretStr = Field(min_length=1)
    postgres_db: str = Field(min_length=1)
    db_connect_timeout_seconds: int = Field(default=3, ge=1)
    # Comma-separated browser origins. Empty means no cross-origin access.
    cors_origins: str = ""
    log_level: str = "INFO"

    api_key: SecretStr = Field(min_length=16)
    max_upload_mb: int = Field(default=10, ge=1, le=50)
    max_pdf_pages: int = Field(default=5, ge=1)
    ocr_timeout_seconds: int = Field(default=60, ge=1)
    upload_rate_limit: str = "30/minute"

    # The GSTIN of the business whose purchase invoices these are.
    company_gstin: str
    rounding_tolerance: Decimal = Field(default=Decimal("1.00"), ge=0, le=5)
    confidence_threshold: float = Field(default=0.8, ge=0, le=1)

    # Email addresses whose invoices are accepted, comma-separated. Empty accepts no email.
    allowed_senders: str = ""
    google_sheet_id: str = ""

    # Tally export. Empty company means the one that is open in Tally.
    tally_company: str = Field(default="", max_length=100)
    tally_purchase_ledger: str = Field(default="Purchase", min_length=1, max_length=100)
    tally_cgst_ledger: str = Field(default="Input CGST", min_length=1, max_length=100)
    tally_sgst_ledger: str = Field(default="Input SGST", min_length=1, max_length=100)
    tally_igst_ledger: str = Field(default="Input IGST", min_length=1, max_length=100)
    tally_cess_ledger: str = Field(default="Input Cess", min_length=1, max_length=100)
    tally_round_off_ledger: str = Field(default="Round Off", min_length=1, max_length=100)

    llm_provider: Literal["gemini", "groq"] = "gemini"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    # Tried when gemini_model is busy. Also reads the file. Empty turns it off.
    gemini_backup_model: str = "gemini-3.1-flash-lite"
    groq_api_key: SecretStr = SecretStr("")
    groq_model: str = "openai/gpt-oss-20b"
    llm_timeout_seconds: int = Field(default=60, ge=1)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_max_output_tokens: int = Field(default=8192, ge=256)
    llm_max_steps: int = Field(default=7, ge=1, le=10)
    llm_retry_delay_seconds: float = Field(default=2.0, ge=0, le=60)
    # USD per million tokens, paid tier, checked 26 December 2026. Used only for cost estimates.
    gemini_input_price: Decimal = Decimal("0.30")
    gemini_output_price: Decimal = Decimal("2.50")
    groq_input_price: Decimal = Decimal("0.17")
    groq_output_price: Decimal = Decimal("0.36")

    @field_validator("cors_origins")
    @classmethod
    def no_wildcard(cls, value: str) -> str:
        if "*" in value:
            raise ValueError("wildcard origins are not allowed")
        return value

    @field_validator("company_gstin")
    @classmethod
    def real_gstin_format(cls, value: str) -> str:
        if not is_valid_gstin(value):
            raise ValueError("is not a valid GSTIN")
        return value

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def allowed_sender_set(self) -> set[str]:
        return {item.strip().lower() for item in self.allowed_senders.split(",") if item.strip()}

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as error:
        # Name the variables but never echo their values, which may be secrets.
        problems = "; ".join(
            f"{str(item['loc'][0]).upper()}: {item['msg']}" for item in error.errors()
        )
        raise ConfigError(f"Invalid configuration. {problems}") from None
