"""Runtime configuration loaded from ``MIRROR_*`` and ``ZHIHU_CLI_*`` env vars."""

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MIRROR_",
        env_file=".env",
        extra="ignore",
    )

    openai_api_key: str = ""
    openai_base_url: str | None = None
    openai_model: str = "gpt-4o-mini"
    session_ttl_seconds: int = 1800
    session_similarity_threshold: float = 0.82
    cors_origins: list[str] = ["http://localhost:3000"]

    zhihu_cli_command: str = Field(
        default="",
        validation_alias=AliasChoices("ZHIHU_CLI_COMMAND"),
    )
    zhihu_cli_timeout_seconds: float = Field(
        default=3.0,
        gt=0,
        validation_alias=AliasChoices("ZHIHU_CLI_TIMEOUT_SECONDS"),
    )
    zhihu_cli_daily_quota: int = Field(
        default=5000,
        ge=1,
        validation_alias=AliasChoices("ZHIHU_CLI_DAILY_QUOTA"),
    )
    zhihu_cli_limit: int = Field(
        default=5,
        ge=1,
        le=10,
        validation_alias=AliasChoices("ZHIHU_CLI_LIMIT"),
    )
    anchor_rerank_enabled: bool = True
    anchor_rerank_timeout_seconds: float = Field(default=5.0, gt=0)
    anchor_conflict_llm_enabled: bool = True
    anchor_conflict_llm_timeout_seconds: float = Field(default=2.0, gt=0)
    anchor_conflict_llm_min_confidence: float = Field(default=0.7, ge=0, le=1)
    relationship_llm_timeout_seconds: float = Field(default=2.0, gt=0)
    relationship_llm_min_confidence: float = Field(default=0.7, ge=0, le=1)


__all__ = ["Settings"]
