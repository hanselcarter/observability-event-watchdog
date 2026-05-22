from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = BACKEND_ROOT / "data"
DEFAULT_UPLOAD_DIR = DEFAULT_DATA_DIR / "uploads"
DEFAULT_DATABASE_URL = f"sqlite:///{DEFAULT_DATA_DIR / 'watchdog.db'}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Intelligent Observability & Event Watchdog"
    app_version: str = "0.1.0"

    data_dir: Path = DEFAULT_DATA_DIR
    upload_dir: Path = DEFAULT_UPLOAD_DIR
    database_url: str = DEFAULT_DATABASE_URL

    anomaly_bucket_minutes: int = 5
    anomaly_lookback_buckets: int = 12
    anomaly_z_threshold: float = 2.5
    anomaly_min_errors: int = 5

    gemini_api_key: str | None = None
    google_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash-lite"

    simulated_webhook_url: str | None = None

    @property
    def resolved_gemini_api_key(self) -> str | None:
        return self.gemini_api_key or self.google_api_key

    @property
    def gemini_enabled(self) -> bool:
        return bool(self.resolved_gemini_api_key)

    @property
    def configured_summary_provider(self) -> str:
        return "gemini" if self.gemini_enabled else "local"


@lru_cache
def get_settings() -> Settings:
    return Settings()
