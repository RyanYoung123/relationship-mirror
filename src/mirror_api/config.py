"""Runtime configuration loaded from ``MIRROR_*`` environment variables."""

from pathlib import Path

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
    anchor_data_path: Path = Path(__file__).parent / "data" / "anchors.json"
    cors_origins: list[str] = ["http://localhost:3000"]


__all__ = ["Settings"]
