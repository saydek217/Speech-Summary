# app/core/config.py
from __future__ import annotations
import os, json
from pathlib import Path
from typing import Any, List, Optional

from pydantic import Field, AliasChoices, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,  # allow OPENAI_API_KEY or openai_api_key
        extra="ignore",        # ignore unknown keys in .env (prevents crashes)
    )

    # App metadata
    PROJECT_NAME: str = "Meeting Notes API"
    PROJECT_DESCRIPTION: str = "Transcription + diarization + meeting notes."
    VERSION: str = "0.1.0"
    API_PREFIX: str = "/api"

    # Tokens / providers
    openai_api_key: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("OPENAI_API_KEY", "openai_api_key"),
    )
    huggingface_token: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("HUGGINGFACE_TOKEN", "huggingface_token"),
    )

    # Limits
    max_mb: int = Field(
        default=50,
        validation_alias=AliasChoices("MAX_MB", "max_mb"),
        description="Max upload size in MB",
    )
    max_min: int = Field(
        default=120,
        validation_alias=AliasChoices("MAX_MIN", "max_min"),
        description="Max audio duration in minutes",
    )

    # Storage (canonical)
    report_storage: str = Field(
        default="storage",
        validation_alias=AliasChoices("REPORT_STORAGE", "report_storage"),
    )

    # Backward-compat shim so code using settings.REPORT_STORAGE still works
    @property
    def REPORT_STORAGE(self) -> str:
        return self.report_storage

    # Summarization options
    summary_model: str = Field(
        default="gpt-4o-mini",
        validation_alias=AliasChoices("SUMMARY_MODEL", "summary_model"),
    )
    summary_lang: str = Field(
        default="auto",
        validation_alias=AliasChoices("SUMMARY_LANG", "summary_lang"),
    )

    # CORS
    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: ["*"],
        validation_alias=AliasChoices("CORS_ORIGINS", "cors_origins"),
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _parse_cors(cls, v: Any) -> List[str]:
        if v is None or v == "":
            return ["*"]
        if isinstance(v, list):
            return [str(x).strip() for x in v if str(x).strip()]
        if isinstance(v, str):
            s = v.strip()
            if s == "*":
                return ["*"]
            try:
                parsed = json.loads(s)
                if isinstance(parsed, list):
                    return [str(x).strip() for x in parsed if str(x).strip()]
            except Exception:
                pass
            return [part.strip() for part in s.split(",") if part.strip()]
        raise ValueError("Invalid CORS_ORIGINS")

    @field_validator("report_storage", mode="after")
    @classmethod
    def _ensure_storage_dir(cls, v: str) -> str:
        Path(v).mkdir(parents=True, exist_ok=True)
        return v

    # SQLAlchemy echo (optional)
    echo_sql: bool = Field(
        default=False,
        validation_alias=AliasChoices("ECHO_SQL", "echo_sql"),
    )

    # Database
    DB_ENGINE: str = Field(default_factory=lambda: os.getenv("DB_ENGINE", "sqlite"))
    DB_USER: str = Field(default_factory=lambda: os.getenv("DB_USER", ""))
    DB_PASSWORD: str = Field(default_factory=lambda: os.getenv("DB_PASSWORD", ""))
    DB_HOST: str = Field(default_factory=lambda: os.getenv("DB_HOST", ""))
    DB_PORT: str = Field(default_factory=lambda: os.getenv("DB_PORT", ""))
    DB_NAME: str = Field(default_factory=lambda: os.getenv("DB_NAME", "db.sqlite3"))

    @property
    def DATABASE_URL(self) -> str:
        """Construct async DB URL."""
        if self.DB_ENGINE == "sqlite":
            # make path absolute to avoid working-dir issues on Windows
            db_path = self.DB_NAME
            if not os.path.isabs(db_path):
                db_path = str(Path(db_path).resolve())
            return f"sqlite+aiosqlite:///{db_path}"
        elif self.DB_ENGINE == "postgresql":
            return (
                f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASSWORD}"
                f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
            )
        return (
            f"{self.DB_ENGINE}://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )

    @property
    def TEST_DATABASE_URL(self) -> str:
        if self.DB_ENGINE == "sqlite":
            db_path = self.DB_NAME + "-test"
            if not os.path.isabs(db_path):
                db_path = str(Path(db_path).resolve())
            return f"sqlite+aiosqlite:///{db_path}"
        elif self.DB_ENGINE == "postgresql":
            return (
                f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASSWORD}"
                f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}-test"
            )
        return (
            f"{self.DB_ENGINE}://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}-test"
        )


settings = Settings()
